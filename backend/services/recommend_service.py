"""
추천 서비스: FeedItem 임베딩 기준으로 같은 카테고리 Product를 유사도 정렬
- 현재: 전체 Product 메모리 비교 (MVP)
- 추후: pgvector 확장으로 교체 권장
"""
from __future__ import annotations
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models.feed_item import FeedItem
from models.product import Product
from services.clip_service import cosine_similarity
from config import settings


async def get_recommendations(
    item: FeedItem,
    db: AsyncSession,
    top_k: int | None = None,
) -> list[dict]:
    top_k = top_k or settings.TOP_K_RECOMMEND
    threshold = settings.SIMILARITY_THRESHOLD

    result = await db.execute(
        select(Product).where(Product.category == item.category)
    )
    products = result.scalars().all()

    item_emb = item.clip_embedding
    scored = []
    for p in products:
        if not p.clip_embedding:
            continue
        score = cosine_similarity(item_emb, p.clip_embedding)
        if score >= threshold:
            scored.append((score, p))

    scored.sort(key=lambda x: x[0], reverse=True)

    return [
        {
            "id":               p.id,
            "shop":             p.shop,
            "name":             p.name,
            "category":         p.category,
            "price":            p.price,
            "product_url":      p.product_url,
            "image_url":        p.image_url,
            "similarity_score": round(score, 4),
        }
        for score, p in scored[:top_k]
    ]
