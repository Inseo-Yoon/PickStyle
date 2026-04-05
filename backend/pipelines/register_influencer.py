"""
인플루언서를 DB에 등록하는 간단한 CLI 헬퍼.
로컬 폴더명(instagram_id)과 매핑해 DB에 삽입.

실행:
    python -m pipelines.register_influencer --name 아이유 --instagram_id dlwlrma
    python -m pipelines.register_influencer --name 에스파카리나 --instagram_id karina_asm
"""
import asyncio, argparse
from database import AsyncSessionLocal, engine
from models import Base, Influencer
from sqlalchemy import select


async def register(name: str, instagram_id: str, profile_img: str | None = None):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        dup = await db.execute(
            select(Influencer).where(Influencer.instagram_id == instagram_id)
        )
        existing = dup.scalar_one_or_none()
        if existing:
            print(f"[skip] 이미 등록됨: {name} (@{instagram_id}) id={existing.id}")
            return existing.id

        inf = Influencer(name=name, instagram_id=instagram_id, profile_img=profile_img)
        db.add(inf)
        await db.commit()
        await db.refresh(inf)
        print(f"[등록 완료] {name} (@{instagram_id}) id={inf.id}")
        return inf.id


if __name__ == "__main__":
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())  # 이 줄 추가
    parser = argparse.ArgumentParser()
    parser.add_argument("--name",          required=True)
    parser.add_argument("--instagram_id",  required=True)
    parser.add_argument("--profile_img",   default=None)
    args = parser.parse_args()
    asyncio.run(register(args.name, args.instagram_id, args.profile_img))
