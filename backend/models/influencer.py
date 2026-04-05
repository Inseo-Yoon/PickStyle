from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base

class Influencer(Base):
    __tablename__ = "influencers"

    id:          Mapped[int]  = mapped_column(primary_key=True, index=True)
    name:        Mapped[str]  = mapped_column(String(100))
    instagram_id:Mapped[str]  = mapped_column(String(100), unique=True)
    profile_img: Mapped[str | None] = mapped_column(Text)
    bio:         Mapped[str | None] = mapped_column(Text)

    feeds: Mapped[list["Feed"]] = relationship(back_populates="influencer", cascade="all, delete")
