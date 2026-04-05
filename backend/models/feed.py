from sqlalchemy import String, Text, ForeignKey, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base

class Feed(Base):
    __tablename__ = "feeds"

    id:             Mapped[int] = mapped_column(primary_key=True, index=True)
    influencer_id:  Mapped[int] = mapped_column(ForeignKey("influencers.id", ondelete="CASCADE"), index=True)
    image_url:      Mapped[str] = mapped_column(Text)
    caption:        Mapped[str | None] = mapped_column(Text)
    instagram_post_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    created_at:     Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now())

    influencer: Mapped["Influencer"] = relationship(back_populates="feeds")
    items:      Mapped[list["FeedItem"]] = relationship(back_populates="feed", cascade="all, delete")
