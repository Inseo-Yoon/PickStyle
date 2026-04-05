"""
지그재그 상품 크롤러 (httpx + JSON API)
"""
from __future__ import annotations
import httpx, re

CATEGORY_IDS: dict[str, str] = {
    "top":    "1001",
    "bottom": "1003",
    "outer":  "1002",
    "acc":    "1005",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Referer": "https://zigzag.kr/",
}


async def crawl_zigzag(category: str, max_items: int = 100) -> list[dict]:
    cat_id = CATEGORY_IDS.get(category)
    if not cat_id:
        return []

    products: list[dict] = []
    page = 1
    async with httpx.AsyncClient(headers=HEADERS, timeout=20, follow_redirects=True) as client:
        while len(products) < max_items:
            url = (
                f"https://api.zigzag.kr/api/2/category_item_list"
                f"?category_id={cat_id}&page={page}&page_size=30&sort_type=POPULAR"
            )
            try:
                resp = await client.get(url)
            except Exception as e:
                print(f"[zigzag] 요청 오류: {e}")
                break

            if resp.status_code != 200:
                print(f"[zigzag] HTTP {resp.status_code}")
                break

            try:
                data = resp.json()
            except Exception:
                print("[zigzag] JSON 파싱 실패")
                break

            items = (
                data.get("item_list")
                or data.get("data", {}).get("list")
                or data.get("list")
                or []
            )
            if not items:
                break

            for item in items:
                name      = item.get("name") or item.get("goods_name") or ""
                price_raw = item.get("price") or item.get("final_price") or 0
                price     = int(re.sub(r"[^0-9]", "", str(price_raw)) or 0)
                goods_id  = item.get("goods_id") or item.get("id") or ""
                img_url   = item.get("thumbnail_url") or item.get("image") or ""
                prod_url  = (
                    f"https://zigzag.kr/catalog/products/{goods_id}"
                    if goods_id else ""
                )

                if name and price and prod_url:
                    products.append({
                        "shop":        "zigzag",
                        "name":        name,
                        "category":    category,
                        "price":       price,
                        "product_url": prod_url,
                        "image_url":   img_url,
                    })

            if len(items) < 30:
                break
            page += 1

    print(f"[zigzag] {len(products)}개 수집 (category={category})")
    return products[:max_items]
