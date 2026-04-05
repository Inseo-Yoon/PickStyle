"""
파이프라인: 로컬 이미지 폴더 스캔 → YOLO 감지 → CLIP 임베딩 → DB 저장

폴더 구조:
    uploaded_images/
    └── {instagram_id}/
        ├── photo1.jpg
        ├── photo2.jpg
        └── ...

실행:
    python -m pipelines.ingest_feed --instagram_id dlwlrma --influencer_id 1
    python -m pipelines.ingest_feed --all   # uploaded_images 하위 모든 폴더 처리
    python -m pipelines.ingest_feed --all --force   # 같은 파일명이 이미 DB에 있어도 삭제 후 다시 YOLO/CLIP
"""
import asyncio, argparse, os
from sqlalchemy import select
from database import AsyncSessionLocal, engine
from models import Base, Feed, FeedItem
from services.yolo_service import detect_items
from services.clip_service import embed_crop
from config import settings
from datetime import datetime, timezone


SUPPORTED_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def scan_local_images(instagram_id: str) -> list[dict]:
    """
    uploaded_images/{instagram_id}/ 폴더를 스캔해서 이미지 목록 반환.
    Returns:
        [{"image_path": "dlwlrma/photo1.jpg", "post_id": "photo1"}, ...]
    """
    folder = os.path.join(settings.IMAGE_DIR, instagram_id)
    if not os.path.isdir(folder):
        print(f"[scan] 폴더 없음: {folder}")
        return []

    results = []
    for fname in sorted(os.listdir(folder)):
        ext = os.path.splitext(fname)[1].lower()
        if ext not in SUPPORTED_EXT:
            continue
        results.append({
            "image_path": f"{instagram_id}/{fname}",          # IMAGE_DIR 기준 상대경로
            "post_id":    os.path.splitext(fname)[0],         # 파일명을 post 식별자로 사용
        })
    return results


async def ingest_influencer(instagram_id: str, influencer_id: int, *, force: bool = False):
    all_images = scan_local_images(instagram_id)
    if not all_images:
        print(f"[ingest] @{instagram_id} — 이미지 없음, 건너뜀")
        return

    # default.* 파일은 피드에서 제외하고 프로필 이미지로 사용
    profile_candidates = [img for img in all_images if img["post_id"].lower() == "default"]
    images = [img for img in all_images if img["post_id"].lower() != "default"]

    print(f"[ingest] @{instagram_id} — {len(images)}장 발견 (피드), {len(profile_candidates)}장 발견 (프로필)")

    async with AsyncSessionLocal() as db:
        # ── 프로필 이미지 업데이트 ────────────────────────────────────────────
        if profile_candidates:
            from models import Influencer
            result = await db.execute(
                select(Influencer).where(Influencer.id == influencer_id)
            )
            influencer = result.scalar_one_or_none()
            if influencer:
                influencer.profile_img = profile_candidates[0]["image_path"]
                print(f"  [profile] {profile_candidates[0]['image_path']} → profile_img 업데이트")
            await db.flush()
        for img in images:
            # ── 중복: 같은 파일명(post_id)의 Feed가 있으면 스킵 (--force면 삭제 후 재처리)
            dup = await db.execute(
                select(Feed).where(Feed.instagram_post_id == img["post_id"])
            )
            existing = dup.scalar_one_or_none()
            if existing:
                if not force:
                    print(f"  [skip] {img['post_id']} 이미 처리됨  (다시 돌리려면 --force)")
                    continue
                await db.delete(existing)
                await db.flush()
                print(f"  [force] {img['post_id']} 기존 피드 삭제 후 재처리")

            # ── Feed 저장 ────────────────────────────────────────────────────
            feed = Feed(
                influencer_id=influencer_id,
                image_url=img["image_path"],
                caption=None,
                instagram_post_id=img["post_id"],
                created_at=datetime.now(timezone.utc),   # ← 이 줄 추가
            )
            db.add(feed)
            await db.flush()   # feed.id 확보

            # ── YOLO 감지 ────────────────────────────────────────────────────
            full_path = os.path.join(settings.IMAGE_DIR, img["image_path"])
            try:
                detections = detect_items(full_path)
            except Exception as e:
                print(f"  [YOLO 오류] {img['post_id']}: {e}")
                detections = []

            print(f"  [{img['post_id']}] {len(detections)}개 아이템 감지")

            # ── CLIP 임베딩 → FeedItem 저장 ──────────────────────────────────
            for det in detections:
                try:
                    emb = embed_crop(full_path, det["bbox"])
                except Exception as e:
                    print(f"    [CLIP 오류] {det['category']}: {e}")
                    emb = None

                fi = FeedItem(
                    feed_id=feed.id,
                    category=det["category"],
                    bbox=det["bbox"],
                    clip_embedding=emb,
                    detector_class=det.get("class_name"),
                )
                db.add(fi)

        await db.commit()
    print(f"[ingest] @{instagram_id} 완료")


async def run(
    instagram_id: str | None,
    influencer_id: int | None,
    process_all: bool,
    force: bool = False,
):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    if process_all:
        # uploaded_images/ 하위 모든 폴더 처리
        # 폴더명과 동일한 instagram_id를 DB에서 조회
        from models import Influencer
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(Influencer))
            influencers = result.scalars().all()
            id_map = {inf.instagram_id: inf.id for inf in influencers}

        base = settings.IMAGE_DIR
        for folder in sorted(os.listdir(base)):
            if not os.path.isdir(os.path.join(base, folder)):
                continue
            if folder not in id_map:
                print(f"[skip] '{folder}' — DB에 등록된 인플루언서 없음")
                continue
            await ingest_influencer(folder, id_map[folder], force=force)
    else:
        if not instagram_id or influencer_id is None:
            print("--instagram_id 와 --influencer_id 를 모두 지정하거나 --all 을 사용하세요")
            return
        await ingest_influencer(instagram_id, influencer_id, force=force)


if __name__ == "__main__":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())  # ← 이 줄 추가
    parser = argparse.ArgumentParser()
    parser.add_argument("--instagram_id",  default=None)
    parser.add_argument("--influencer_id", default=None, type=int)
    parser.add_argument("--all",           action="store_true")
    parser.add_argument(
        "--force",
        action="store_true",
        help="같은 post_id 피드가 있어도 삭제하고 YOLO/CLIP 다시 실행",
    )
    args = parser.parse_args()
    asyncio.run(
        run(args.instagram_id, args.influencer_id, args.all, force=args.force)
    )
