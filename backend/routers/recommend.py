from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from models import FeedItem
from schemas.product import ProductRecommendOut
from services.recommend_service import get_recommendations

router = APIRouter(prefix="/api/recommend", tags=["recommend"])

@router.get("/item/{feed_item_id}", response_model=list[ProductRecommendOut])
async def recommend_by_item(feed_item_id: int, db: AsyncSession = Depends(get_db)):
    item = await db.get(FeedItem, feed_item_id)
    if not item:
        raise HTTPException(404, "FeedItem not found")
    if not item.clip_embedding:
        raise HTTPException(422, "Embedding not yet computed for this item")
    results = await get_recommendations(item, db)
    return results
