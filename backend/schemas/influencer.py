from pydantic import BaseModel

class InfluencerOut(BaseModel):
    id: int
    name: str
    instagram_id: str
    profile_img: str | None
    bio: str | None

    model_config = {"from_attributes": True}

class InfluencerCreate(BaseModel):
    name: str
    instagram_id: str
    profile_img: str | None = None
    bio: str | None = None
