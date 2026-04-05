from pydantic import BaseModel
from typing import Any

class FeedItemOut(BaseModel):
    id: int
    feed_id: int
    category: str
    bbox: list[float]
    detector_class: str | None = None
    model_config = {"from_attributes": True}
