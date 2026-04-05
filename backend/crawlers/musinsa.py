"""
무신사 상품 크롤러 (Playwright — XHR 인터셉트)
실제 API: https://api.musinsa.com/api2/dp/v2/plp/goods?gf=A&sortCode=POPULAR&category={code}&size=60&page={n}
"""
from __future__ import annotations
import asyncio
from playwright.async_api import async_playwright

CATEGORY_CODES: dict[str, str] = {
    "top":    "001",
    "bottom": "003",
    "outer":  "002",
    "acc":    "101",
}


async def crawl_musinsa(category: str, max_items: int = 100) -> list[dict]:
    code = CATEGORY_CODES.get(category)
    if not code:
        return []

    products: list[dict] = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        )

        async def handle_response(resp):
            if "api2/dp/v2/plp/goods" in resp.url and resp.status == 200:
                try:
                    data = await resp.json()
                    items = data.get("data", {}).get("list", [])
                    for item in items:
                        name     = item.get("goodsName") or ""
                        price    = item.get("price") or item.get("normalPrice") or 0
                        goods_no = item.get("goodsNo") or ""
                        img_url  = item.get("thumbnail") or ""
                        prod_url = item.get("goodsLinkUrl") or (
                            f"https://www.musinsa.com/products/{goods_no}" if goods_no else ""
                        )
                        if name and price and prod_url:
                            products.append({
                                "shop":        "musinsa",
                                "name":        name,
                                "category":    category,
                                "price":       int(price),
                                "product_url": prod_url,
                                "image_url":   img_url,
                            })
                except Exception:
                    pass

        page.on("response", handle_response)

        url = f"https://www.musinsa.com/category/{code}/goods?gf=A"
        await page.goto(url, timeout=30000, wait_until="networkidle")

        # 스크롤로 추가 페이지 로드
        prev = 0
        for _ in range(5):
            if len(products) >= max_items:
                break
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(2)
            if len(products) == prev:
                break
            prev = len(products)

        await browser.close()

    print(f"[musinsa] {len(products)}개 수집 (category={category})")
    return products[:max_items]
