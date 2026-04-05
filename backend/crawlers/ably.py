"""
에이블리 상품 크롤러 (httpx + JSON API)
"""
from __future__ import annotations
import httpx, re

CATEGORY_CODES: dict[str, str] = {
    "top":    "cat_1001",
    "bottom": "cat_1003",
    "outer":  "cat_1002",
    "acc":    "cat_1005",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Referer": "https://a-bly.com/",
}


async def crawl_ably(category: str, max_items: int = 100) -> list[dict]:
    code = CATEGORY_CODES.get(category)
    if not code:
        return []

    products: list[dict] = []
    page = 1
    async with httpx.AsyncClient(headers=HEADERS, timeout=20, follow_redirects=True) as client:
        while len(products) < max_items:
            url = (
                f"https://api.a-bly.com/api/v2/goods/list"
                f"?categoryId={code}&page={page}&pageSize=30&sort=popular"
            )
            try:
                resp = await client.get(url)
            except Exception as e:
                print(f"[ably] 요청 오류: {e}")
                break

            if resp.status_code != 200:
                print(f"[ably] HTTP {resp.status_code}")
                break

            try:
                data = resp.json()
            except Exception:
                print("[ably] JSON 파싱 실패")
                break

            items = (
                data.get("data", {}).get("list")
                or data.get("data", {}).get("goods")
                or data.get("list")
                or data.get("goods")
                or []
            )
            if not items:
                break

            for item in items:
                name      = item.get("name") or item.get("goodsName") or ""
                price_raw = item.get("price") or item.get("salePrice") or 0
                price     = int(re.sub(r"[^0-9]", "", str(price_raw)) or 0)
                goods_id  = item.get("id") or item.get("goodsId") or ""
                img_url   = item.get("imageUrl") or item.get("thumbnail") or ""
                prod_url  = (
                    f"https://a-bly.com/goods/{goods_id}"
                    if goods_id else ""
                )

                if name and price and prod_url:
                    products.append({
                        "shop":        "ably",
                        "name":        name,
                        "category":    category,
                        "price":       price,
                        "product_url": prod_url,
                        "image_url":   img_url,
                    })

            if len(items) < 30:
                break
            page += 1

    print(f"[ably] {len(products)}개 수집 (category={category})")
    return products[:max_items]
