from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import ForeignKey, String, create_engine
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
    sessionmaker,
)

from config import cfg

engine = create_engine(
    cfg.database_url,
    connect_args={"check_same_thread": False},
    future=True,
)
SessionFactory = sessionmaker(engine, future=True)


def now_naive_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)

    owned_lots: Mapped[list["Lot"]] = relationship(
        back_populates="seller", foreign_keys="Lot.seller_id"
    )
    placed_bids: Mapped[list["Bid"]] = relationship(back_populates="author")

    def __repr__(self) -> str:
        return f"User(id={self.id!r}, name={self.name!r})"


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)

    lots: Mapped[list["Lot"]] = relationship(back_populates="category")


class Lot(Base):
    __tablename__ = "lots"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), nullable=False)
    seller_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    start_price: Mapped[int] = mapped_column(nullable=False)
    step: Mapped[int] = mapped_column(nullable=False)
    ends_at: Mapped[datetime] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(default=now_naive_utc, nullable=False)

    category: Mapped[Category] = relationship(back_populates="lots")
    seller: Mapped[User] = relationship(
        back_populates="owned_lots", foreign_keys=[seller_id]
    )
    bids: Mapped[list["Bid"]] = relationship(
        back_populates="lot", order_by="Bid.amount.desc()"
    )

    @property
    def has_finished(self) -> bool:
        return self.ends_at <= now_naive_utc()

    @property
    def top_bid(self) -> Optional["Bid"]:
        if not self.bids:
            return None
        return max(self.bids, key=lambda b: b.amount)

    @property
    def current_price(self) -> int:
        top = self.top_bid
        return top.amount if top else self.start_price

    @property
    def min_next_bid(self) -> int:
        return self.current_price + self.step

    @property
    def current_leader(self) -> Optional[User]:
        top = self.top_bid
        return top.author if top else None


class Bid(Base):
    __tablename__ = "bids"

    id: Mapped[int] = mapped_column(primary_key=True)
    lot_id: Mapped[int] = mapped_column(ForeignKey("lots.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    amount: Mapped[int] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(default=now_naive_utc, nullable=False)

    lot: Mapped[Lot] = relationship(back_populates="bids")
    author: Mapped[User] = relationship(back_populates="placed_bids")