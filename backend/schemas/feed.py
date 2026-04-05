from pydantic import BaseModel
from datetime import datetime

class FeedOut(BaseModel):
    id: int
    influencer_id: int
    image_url: str
    caption: str | None
    created_at: datetime | None   # ← None 허용으로 변경

    model_config = {"from_attributes": True}
