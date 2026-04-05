from pydantic import BaseModel

class ProductRecommendOut(BaseModel):
    id: int
    shop: str
    name: str
    category: str
    price: int
    product_url: str
    image_url: str
    similarity_score: float

    model_config = {"from_attributes": True}
