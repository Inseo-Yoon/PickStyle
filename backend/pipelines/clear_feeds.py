"""
피드 / 피드 아이템(박스·CLIP)을 DB에서 비워서 ingest_feed 로 YOLO·CLIP을 처음부터 다시 넣을 수 있게 함.

실행 (backend 폴더에서):
    python -m pipelines.clear_feeds --yes
    python -m pipelines.clear_feeds --yes --also-products   # 상품 추천용 products 도 비움

이후 재수집:
    python -m pipelines.ingest_feed --all
"""
import argparse
import asyncio

from sqlalchemy import text

from database import engine


async def run(*, truncate_products: bool) -> None:
    async with engine.begin() as conn:
        # feed_items → feeds 순이 아니라, feeds CASCADE 로 자식(feed_items)까지 삭제
        await conn.execute(text("TRUNCATE TABLE feeds RESTART IDENTITY CASCADE"))
        if truncate_products:
            await conn.execute(text("TRUNCATE TABLE products RESTART IDENTITY CASCADE"))
    print("[clear_feeds] 완료: feeds(+feed_items)" + (" + products" if truncate_products else ""))


def main() -> None:
    parser = argparse.ArgumentParser(description="피드 데이터 삭제 후 재분석용")
    parser.add_argument(
        "--yes",
        action="store_true",
        help="확인 없이 TRUNCATE 실행 (실수 방지용으로 기본은 미지정 시 종료)",
    )
    parser.add_argument(
        "--also-products",
        action="store_true",
        help="products 테이블도 비움 (쇼핑몰 상품·임베딩까지 다시 넣을 때)",
    )
    args = parser.parse_args()
    if not args.yes:
        print("실행하려면 다음처럼 --yes 를 붙이세요:")
        print("  python -m pipelines.clear_feeds --yes")
        print("  python -m pipelines.clear_feeds --yes --also-products")
        return
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(run(truncate_products=args.also_products))


if __name__ == "__main__":
    main()
