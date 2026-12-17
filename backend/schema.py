# schema.py
from datetime import timedelta
import strawberry
from database import SessionLocal
from models import Lot, Bid, User, Category
from services.auction import auction
from services.connection_manager import manager
from utils import utcnow, iso


@strawberry.type
class CategoryT:
    id: int
    name: str

@strawberry.type
class UserT:
    id: int
    username: str

@strawberry.type
class BidT:
    id: int
    lot_id: int
    amount: float
    bidder_id: int
    bidder_name: str
    created_at: str

@strawberry.type
class LotT:
    id: int
    title: str
    description: str
    category_id: int
    category_name: str
    seller_id: int
    seller_name: str
    start_price: float
    current_price: float
    min_step: float
    ends_at: str
    status: str
    winner_id: int | None
    winner_name: str | None
    bids_count: int
    bids: list[BidT]

@strawberry.type
class MyBidT:
    id: int
    amount: float
    created_at: str
    lot_id: int
    lot_title: str
    lot_status: str
    current_price: float
    is_top: bool


def to_lot(lot: Lot, with_bids: bool = True) -> LotT:
    return LotT(
        id=lot.id, title=lot.title, description=lot.description,
        category_id=lot.category_id, category_name=lot.category.name,
        seller_id=lot.seller_id, seller_name=lot.seller.username,
        start_price=lot.start_price, current_price=lot.current_price,
        min_step=lot.min_step, ends_at=iso(lot.ends_at), status=lot.status,
        winner_id=lot.winner_id, winner_name=lot.winner.username if lot.winner else None,
        bids_count=len(lot.bids),
        bids=[BidT(id=b.id, lot_id=b.lot_id, amount=b.amount, bidder_id=b.bidder_id,
                   bidder_name=b.bidder.username, created_at=iso(b.created_at))
              for b in (lot.bids[:20] if with_bids else [])],
    )


@strawberry.type
class Query:
    @strawberry.field
    def categories(self) -> list[CategoryT]:
        with SessionLocal() as s:
            return [CategoryT(id=c.id, name=c.name) for c in s.query(Category).all()]

    @strawberry.field
    def users(self) -> list[UserT]:
        with SessionLocal() as s:
            return [UserT(id=u.id, username=u.username) for u in s.query(User).all()]

    @strawberry.field
    def lots(self, category_id: int | None = None, status: str | None = None,
             search: str | None = None, min_price: float | None = None,
             max_price: float | None = None) -> list[LotT]:
        with SessionLocal() as s:
            q = s.query(Lot)
            if category_id is not None: q = q.filter(Lot.category_id == category_id)
            if status:                  q = q.filter(Lot.status == status)
            if search:                  q = q.filter(Lot.title.ilike(f"%{search}%"))
            if min_price is not None:   q = q.filter(Lot.current_price >= min_price)
            if max_price is not None:   q = q.filter(Lot.current_price <= max_price)
            return [to_lot(l, with_bids=False) for l in q.order_by(Lot.ends_at).all()]

    @strawberry.field
    def lot(self, id: int) -> LotT | None:
        with SessionLocal() as s:
            lot = s.get(Lot, id)
            return to_lot(lot) if lot else None

    @strawberry.field
    def my_lots(self, user_id: int) -> list[LotT]:
        with SessionLocal() as s:
            lots = s.query(Lot).filter(Lot.seller_id == user_id).all()
            return [to_lot(l, with_bids=False) for l in lots]

    @strawberry.field
    def my_bids(self, user_id: int) -> list[MyBidT]:
        with SessionLocal() as s:
            bids = (s.query(Bid).filter(Bid.bidder_id == user_id)
                    .order_by(Bid.created_at.desc()).all())
            return [MyBidT(id=b.id, amount=b.amount, created_at=iso(b.created_at),
                           lot_id=b.lot_id, lot_title=b.lot.title, lot_status=b.lot.status,
                           current_price=b.lot.current_price,
                           is_top=b.amount == b.lot.current_price) for b in bids]


@strawberry.input
class CreateLotInput:
    title: str
    category_id: int
    seller_id: int
    start_price: float
    description: str = ""
    min_step: float = 10.0
    duration_minutes: int = 60


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def create_lot(self, input: CreateLotInput) -> LotT:
        with SessionLocal() as s:
            lot = Lot(title=input.title, description=input.description,
                      category_id=input.category_id, seller_id=input.seller_id,
                      start_price=input.start_price, current_price=input.start_price,
                      min_step=input.min_step,
                      ends_at=utcnow() + timedelta(minutes=input.duration_minutes))
            s.add(lot); s.commit(); s.refresh(lot)
            result = to_lot(lot, with_bids=False)
            lot_id, title = lot.id, lot.title
        await manager.broadcast({"type": "lot_created", "lot_id": lot_id, "title": title})
        return result

    @strawberry.mutation
    async def place_bid(self, lot_id: int, user_id: int, amount: float) -> LotT:
        await auction.place_bid(lot_id, user_id, amount)   # ValueError → ошибка GraphQL
        with SessionLocal() as s:
            return to_lot(s.get(Lot, lot_id))


schema = strawberry.Schema(query=Query, mutation=Mutation)