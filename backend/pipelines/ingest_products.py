"""
파이프라인: 쇼핑몰 상품 크롤링 → 이미지 다운로드 → CLIP 임베딩 → DB 저장

실행:
    python -m pipelines.ingest_products --shop musinsa --category top
"""
import asyncio, argparse, os, httpx, hashlib
from database import AsyncSessionLocal, engine
from models import Base, Product
from crawlers.musinsa import crawl_musinsa
from crawlers.ably    import crawl_ably
from crawlers.zigzag  import crawl_zigzag
from services.clip_service import embed_image_path
from config import settings

CRAWLERS = {
    "musinsa": crawl_musinsa,
    "ably":    crawl_ably,
    "zigzag":  crawl_zigzag,
}

PRODUCT_IMG_DIR = os.path.join(settings.IMAGE_DIR, "products")
os.makedirs(PRODUCT_IMG_DIR, exist_ok=True)


async def download_image(url: str) -> str | None:
    if not url:
        return None
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return None
        ext      = url.split(".")[-1].split("?")[0][:4]
        fname    = hashlib.md5(url.encode()).hexdigest() + f".{ext}"
        fpath    = os.path.join(PRODUCT_IMG_DIR, fname)
        with open(fpath, "wb") as f:
            f.write(resp.content)
        return f"products/{fname}"
    except Exception:
        return None


async def run(shop: str, category: str, max_items: int = 100):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    crawler  = CRAWLERS.get(shop)
    if not crawler:
        print(f"Unknown shop: {shop}")
        return

    products = await crawler(category, max_items)
    print(f"[ingest_products] {len(products)} products crawled from {shop}/{category}")

    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        for raw in products:
            local_img = await download_image(raw["image_url"])
            if not local_img:
                continue
            emb = embed_image_path(os.path.join(settings.IMAGE_DIR, local_img))

            prod = Product(
                shop=raw["shop"],
                name=raw["name"],
                category=raw["category"],
                price=raw["price"],
                product_url=raw["product_url"],
                image_url=local_img,
                clip_embedding=emb,
            )
            db.add(prod)

        await db.commit()
    print("[ingest_products] Done.")


if __name__ == "__main__":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    parser = argparse.ArgumentParser()
    parser.add_argument("--shop",      required=True, choices=["musinsa","ably","zigzag"])
    parser.add_argument("--category",  required=True, choices=["top","bottom","outer","acc"])
    parser.add_argument("--max_items", default=100, type=int)
    args = parser.parse_args()
    asyncio.run(run(args.shop, args.category, args.max_items))
