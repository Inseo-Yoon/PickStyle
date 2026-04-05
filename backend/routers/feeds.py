from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Feed
from schemas.feed import FeedOut

router = APIRouter(prefix="/api/feeds", tags=["feeds"])

@router.get("", response_model=list[FeedOut])
async def list_feeds(influencer_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Feed)
        .where(Feed.influencer_id == influencer_id)
        .where(~Feed.instagram_post_id.ilike("default"))
        .order_by(Feed.created_at.desc())
    )
    return result.scalars().all()

@router.get("/{feed_id}", response_model=FeedOut)
async def get_feed(feed_id: int, db: AsyncSession = Depends(get_db)):
    obj = await db.get(Feed, feed_id)
    if not obj:
        raise HTTPException(404, "Not found")
    return obj
