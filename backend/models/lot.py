# models/lot.py
from datetime import datetime
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base

class Lot(Base):
    __tablename__ = "lots"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    description: Mapped[str] = mapped_column(default="")
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    seller_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    start_price: Mapped[float]
    current_price: Mapped[float]
    min_step: Mapped[float] = mapped_column(default=10.0)
    ends_at: Mapped[datetime]
    status: Mapped[str] = mapped_column(default="active")      # active | finished
    winner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), default=None)

    category = relationship("Category")
    seller   = relationship("User", foreign_keys=[seller_id])
    winner   = relationship("User", foreign_keys=[winner_id])
    bids     = relationship("Bid", back_populates="lot", order_by="Bid.amount.desc()")