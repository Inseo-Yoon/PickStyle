from sqlalchemy import String, Text, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy import Float
from database import Base

class FeedItem(Base):
    __tablename__ = "feed_items"

    id:       Mapped[int] = mapped_column(primary_key=True, index=True)
    feed_id:  Mapped[int] = mapped_column(ForeignKey("feeds.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(50))   # top / bottom / outer / acc
    detector_class: Mapped[str | None] = mapped_column(String(120), nullable=True)  # YOLO 세부 클래스명 (acc 구분)
    bbox:     Mapped[object] = mapped_column(JSON)       # [x1, y1, x2, y2]
    clip_embedding: Mapped[object | None] = mapped_column(JSON)  # list[float] 512-dim

    feed: Mapped["Feed"] = relationship(back_populates="items")
