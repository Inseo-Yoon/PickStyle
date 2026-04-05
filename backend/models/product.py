from sqlalchemy import String, Text, Integer, Float
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import JSON
from database import Base

class Product(Base):
    __tablename__ = "products"

    id:          Mapped[int]   = mapped_column(primary_key=True, index=True)
    shop:        Mapped[str]   = mapped_column(String(50), index=True)   # musinsa / ably / zigzag
    name:        Mapped[str]   = mapped_column(Text)
    category:    Mapped[str]   = mapped_column(String(50), index=True)
    price:       Mapped[int]   = mapped_column(Integer)
    product_url: Mapped[str]   = mapped_column(Text)
    image_url:   Mapped[str]   = mapped_column(Text)
    clip_embedding: Mapped[object | None] = mapped_column(JSON)          # list[float] 512-dim
