"""
CLIP 모델 교체 후 임베딩만 재생성 (크롤링/YOLO 없이)

실행:
    python -m pipelines.reembed           # products + feed_items 전체
    python -m pipelines.reembed --products  # 상품만
    python -m pipelines.reembed --feeds     # 피드 아이템만
"""
import asyncio, argparse, os
from sqlalchemy import select
from database import AsyncSessionLocal, engine
from models import Base, Product, FeedItem
from services.clip_service import embed_image_path, embed_crop
from config import settings


async def reembed_products():
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Product))
        products = result.scalars().all()
        print(f"[reembed] 상품 {len(products)}개 재임베딩 시작")
        for i, p in enumerate(products):
            local_path = os.path.join(settings.IMAGE_DIR, p.image_url)
            if not os.path.exists(local_path):
                print(f"  [skip] 이미지 없음: {local_path}")
                continue
            try:
                p.clip_embedding = embed_image_path(local_path)
            except Exception as e:
                print(f"  [오류] {p.name}: {e}")
                continue
            if (i + 1) % 10 == 0:
                await db.flush()
                print(f"  {i+1}/{len(products)} 완료")
        await db.commit()
    print("[reembed] 상품 임베딩 완료")


async def reembed_feeds():
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(FeedItem))
        items = result.scalars().all()
        print(f"[reembed] FeedItem {len(items)}개 재임베딩 시작")

        # feed_id → image_path 캐시
        from models import Feed
        feeds_result = await db.execute(select(Feed))
        feed_map = {f.id: f.image_url for f in feeds_result.scalars().all()}

        for i, fi in enumerate(items):
            img_rel = feed_map.get(fi.feed_id)
            if not img_rel:
                continue
            full_path = os.path.join(settings.IMAGE_DIR, img_rel)
            if not os.path.exists(full_path):
                print(f"  [skip] 이미지 없음: {full_path}")
                continue
            try:
                fi.clip_embedding = embed_crop(full_path, fi.bbox)
            except Exception as e:
                print(f"  [오류] feed_item {fi.id}: {e}")
                continue
            if (i + 1) % 10 == 0:
                await db.flush()
                print(f"  {i+1}/{len(items)} 완료")
        await db.commit()
    print("[reembed] FeedItem 임베딩 완료")


async def run(do_products: bool, do_feeds: bool):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    if do_products:
        await reembed_products()
    if do_feeds:
        await reembed_feeds()


if __name__ == "__main__":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    parser = argparse.ArgumentParser()
    parser.add_argument("--products", action="store_true")
    parser.add_argument("--feeds",    action="store_true")
    args = parser.parse_args()

    do_products = args.products or (not args.products and not args.feeds)
    do_feeds    = args.feeds    or (not args.products and not args.feeds)

    asyncio.run(run(do_products, do_feeds))
