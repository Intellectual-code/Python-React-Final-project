from datetime import timedelta, timezone

import strawberry
from sqlalchemy import or_, select, update
from strawberry.fastapi import GraphQLRouter

from models import Bid, Category, Lot, SessionLocal, User, utcnow
from routers.sse import publish

MAX_MONEY = 1_000_000_000


def iso(dt):
    return dt.replace(tzinfo=timezone.utc).isoformat()


@strawberry.type
class UserType:
    id: int
    name: str


@strawberry.type
class CategoryType:
    id: int
    name: str


@strawberry.type
class BidType:
    id: int
    amount: int
    user_name: str
    created_at: str


@strawberry.type
class LotType:
    id: int
    title: str
    description: str
    price: int
    step: int
    min_bid: int
    ends_at: str
    ended: bool
    category: str
    seller_id: int
    seller_name: str
    leader_id: int | None
    leader_name: str | None
    bids: list[BidType]


def to_lot(lot: Lot) -> LotType:
    return LotType(
        id=lot.id, title=lot.title, description=lot.description, price=lot.price, step=lot.step,
        min_bid=lot.price + lot.step,
        ends_at=iso(lot.ends_at), ended=lot.ends_at <= utcnow(), category=lot.category.name,
        seller_id=lot.seller_id, seller_name=lot.seller.name,
        leader_id=lot.leader_id, leader_name=lot.leader.name if lot.leader else None,
        bids=[BidType(id=b.id, amount=b.amount, user_name=b.user.name, created_at=iso(b.created_at)) for b in lot.bids],
    )


def require_user(db, user_id: int) -> User:
    user = db.get(User, user_id)
    if not user:
        raise ValueError("Пользователь не найден. Войдите заново.")
    return user


@strawberry.type
class Query:
    @strawberry.field
    def categories(self) -> list[CategoryType]:
        with SessionLocal() as db:
            return [CategoryType(id=c.id, name=c.name) for c in db.scalars(select(Category))]

    @strawberry.field
    def lots(self, category_id: int | None = None, search: str = "", status: str = "all",
             seller_id: int | None = None, bidder_id: int | None = None) -> list[LotType]:
        query = select(Lot).order_by(Lot.id.desc())
        if category_id:
            query = query.where(Lot.category_id == category_id)
        if seller_id:
            query = query.where(Lot.seller_id == seller_id)
        if bidder_id:
            query = query.where(Lot.bids.any(Bid.user_id == bidder_id))
        if status == "active":
            query = query.where(Lot.ends_at > utcnow())
        elif status == "ended":
            query = query.where(Lot.ends_at <= utcnow())
        with SessionLocal() as db:
            return [to_lot(x) for x in db.scalars(query) if search.strip().casefold() in x.title.casefold()]

    @strawberry.field
    def lot(self, id: int) -> LotType:
        with SessionLocal() as db:
            lot = db.get(Lot, id)
            if not lot:
                raise ValueError("Лот не найден")
            return to_lot(lot)

@strawberry.type
class Mutation:
    @strawberry.mutation
    def login(self, name: str) -> UserType:
        name = name.strip()
        if not 2 <= len(name) <= 30:
            raise ValueError("Имя должно содержать от 2 до 30 символов")
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.name == name))
            if not user:
                user = User(name=name)
                db.add(user)
                db.commit()
            return UserType(id=user.id, name=user.name)

    @strawberry.mutation
    async def create_lot(self, user_id: int, title: str, description: str, category_id: int,
                         start_price: int, step: int, duration_minutes: int) -> LotType:
        title, description = title.strip(), description.strip()
        if not 3 <= len(title) <= 100:
            raise ValueError("Название: от 3 до 100 символов")
        if len(description) > 1000:
            raise ValueError("Описание: не больше 1000 символов")
        if not (1 <= start_price <= MAX_MONEY and 1 <= step <= MAX_MONEY):
            raise ValueError("Цена и шаг: от 1 до 1 000 000 000 ₽")
        if not 1 <= duration_minutes <= 10080:
            raise ValueError("Длительность: от 1 минуты до 7 дней")
        with SessionLocal() as db:
            require_user(db, user_id)
            if not db.get(Category, category_id):
                raise ValueError("Выберите категорию")
            lot = Lot(title=title, description=description, category_id=category_id, seller_id=user_id,
                      start_price=start_price, price=start_price, step=step,
                      ends_at=utcnow() + timedelta(minutes=duration_minutes))
            db.add(lot)
            db.commit()
            result = to_lot(db.get(Lot, lot.id))
        publish()
        return result

    @strawberry.mutation
    async def place_bid(self, user_id: int, lot_id: int, amount: int) -> LotType:
        if not 1 <= amount <= MAX_MONEY:
            raise ValueError("Сумма ставки: от 1 до 1 000 000 000 ₽")
        with SessionLocal() as db:
            require_user(db, user_id)
            changed = db.execute(
                update(Lot)
                .where(
                    Lot.id == lot_id,
                    Lot.ends_at > utcnow(),
                    Lot.seller_id != user_id,
                    or_(Lot.leader_id.is_(None), Lot.leader_id != user_id),
                    Lot.price + Lot.step <= amount,
                )
                .values(price=amount, leader_id=user_id)
            ).rowcount
            if not changed:
                lot = db.get(Lot, lot_id)
                if not lot:
                    raise ValueError("Лот не найден")
                if lot.ends_at <= utcnow():
                    raise ValueError("Торги уже окончены")
                if lot.seller_id == user_id:
                    raise ValueError("Нельзя делать ставку на свой лот")
                if lot.leader_id == user_id:
                    raise ValueError("Ваша ставка уже лидирует")
                raise ValueError(f"Минимальная ставка: {lot.price + lot.step} ₽")
            db.add(Bid(lot_id=lot_id, user_id=user_id, amount=amount))
            db.commit()
            result = to_lot(db.get(Lot, lot_id, populate_existing=True))
        publish()
        return result


router = GraphQLRouter(strawberry.Schema(query=Query, mutation=Mutation))
