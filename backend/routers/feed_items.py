from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Feed, FeedItem
from schemas.feed_item import FeedItemOut

router = APIRouter(prefix="/api/feeds", tags=["feed_items"])

@router.get("/{feed_id}/items", response_model=list[FeedItemOut])
async def get_feed_items(feed_id: int, db: AsyncSession = Depends(get_db)):
    feed = await db.get(Feed, feed_id)
    if not feed:
        raise HTTPException(404, "Feed not found")
    result = await db.execute(
        select(FeedItem).where(FeedItem.feed_id == feed_id)
    )
    return result.scalars().all()
