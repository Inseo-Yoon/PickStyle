from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Influencer
from schemas.influencer import InfluencerOut, InfluencerCreate

router = APIRouter(prefix="/api/influencers", tags=["influencers"])

@router.get("", response_model=list[InfluencerOut])
async def list_influencers(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Influencer).order_by(Influencer.id))
    return result.scalars().all()

@router.post("", response_model=InfluencerOut)
async def create_influencer(body: InfluencerCreate, db: AsyncSession = Depends(get_db)):
    obj = Influencer(**body.model_dump())
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj

@router.delete("/{influencer_id}")
async def delete_influencer(influencer_id: int, db: AsyncSession = Depends(get_db)):
    obj = await db.get(Influencer, influencer_id)
    if not obj:
        raise HTTPException(404, "Not found")
    await db.delete(obj)
    await db.commit()
    return {"ok": True}
