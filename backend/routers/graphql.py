import asyncio
from datetime import timedelta, timezone
from typing import Optional

import strawberry
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from strawberry.fastapi import GraphQLRouter

from models import (
    Bid,
    Category,
    Lot,
    SessionFactory,
    User,
    now_naive_utc,
)
from routers.sse import hub

MAX_MONEY = 1_000_000_000


class AuctionError(Exception):
    pass


class NotFound(AuctionError):
    pass


class RuleViolation(AuctionError):
    pass


def _iso(dt_naive: "datetime") -> str:
    return dt_naive.replace(tzinfo=timezone.utc).isoformat()


def _fetch_lot(db, lot_id: int) -> Lot:
    stmt = (
        select(Lot)
        .options(
            selectinload(Lot.bids).selectinload(Bid.author),
            selectinload(Lot.category),
            selectinload(Lot.seller),
        )
        .where(Lot.id == lot_id)
        .execution_options(populate_existing=True)
    )
    lot = db.scalar(stmt)
    if lot is None:
        raise NotFound("Лот не найден")
    return lot


def _enrich(lot: Lot) -> "LotType":
    leader = lot.current_leader
    return LotType(
        id=lot.id,
        title=lot.title,
        description=lot.description,
        price=lot.current_price,
        step=lot.step,
        min_bid=lot.min_next_bid,
        ends_at=_iso(lot.ends_at),
        ended=lot.has_finished,
        category=lot.category.name,
        seller_id=lot.seller_id,
        seller_name=lot.seller.name,
        leader_id=leader.id if leader else None,
        leader_name=leader.name if leader else None,
        bids=[
            BidType(
                id=b.id,
                amount=b.amount,
                user_name=b.author.name,
                created_at=_iso(b.created_at),
            )
            for b in lot.bids
        ],
    )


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
    leader_id: Optional[int]
    leader_name: Optional[str]
    bids: list[BidType]


@strawberry.type
class Query:
    @strawberry.field
    def categories(self) -> list[CategoryType]:
        with SessionFactory() as db:
            rows = db.scalars(select(Category).order_by(Category.name))
            return [CategoryType(id=c.id, name=c.name) for c in rows]

    @strawberry.field
    def lots(
        self,
        category_id: Optional[int] = None,
        search: str = "",
        status: str = "all",
        seller_id: Optional[int] = None,
        bidder_id: Optional[int] = None,
    ) -> list[LotType]:
        needle = search.strip().casefold()
        stmt = (
            select(Lot)
            .options(
                selectinload(Lot.bids).selectinload(Bid.author),
                selectinload(Lot.category),
                selectinload(Lot.seller),
            )
            .order_by(Lot.id.desc())
        )
        if category_id is not None:
            stmt = stmt.where(Lot.category_id == category_id)
        if seller_id is not None:
            stmt = stmt.where(Lot.seller_id == seller_id)
        if bidder_id is not None:
            stmt = stmt.where(Lot.bids.any(Bid.user_id == bidder_id))

        now = now_naive_utc()
        if status == "active":
            stmt = stmt.where(Lot.ends_at > now)
        elif status == "ended":
            stmt = stmt.where(Lot.ends_at <= now)

        with SessionFactory() as db:
            lots = list(db.scalars(stmt))
            if needle:
                lots = [lot for lot in lots if needle in lot.title.casefold()]
            return [_enrich(lot) for lot in lots]

    @strawberry.field
    def lot(self, id: int) -> LotType:
        with SessionFactory() as db:
            return _enrich(_fetch_lot(db, id))


_bid_gate = asyncio.Lock()


def _validate_lot_input(
    title: str, description: str, start_price: int, step: int, duration: int
) -> tuple[str, str]:
    title = title.strip()
    description = description.strip()
    if not 3 <= len(title) <= 100:
        raise RuleViolation("Название: от 3 до 100 символов")
    if len(description) > 1000:
        raise RuleViolation("Описание: не длиннее 1000 символов")
    if not 1 <= start_price <= MAX_MONEY:
        raise RuleViolation("Начальная цена вне допустимого диапазона")
    if not 1 <= step <= MAX_MONEY:
        raise RuleViolation("Шаг вне допустимого диапазона")
    if not 1 <= duration <= 10_080:
        raise RuleViolation("Длительность: от 1 минуты до 7 суток")
    return title, description


@strawberry.type
class Mutation:
    @strawberry.mutation
    def login(self, name: str) -> UserType:
        name = name.strip()
        if not 2 <= len(name) <= 30:
            raise RuleViolation("Имя должно содержать от 2 до 30 символов")
        with SessionFactory() as db:
            user = db.scalar(select(User).where(User.name == name))
            if user is None:
                user = User(name=name)
                db.add(user)
                db.commit()
                db.refresh(user)
            return UserType(id=user.id, name=user.name)

    @strawberry.mutation
    async def create_lot(
        self,
        user_id: int,
        title: str,
        description: str,
        category_id: int,
        start_price: int,
        step: int,
        duration_minutes: int,
    ) -> LotType:
        title, description = _validate_lot_input(
            title, description, start_price, step, duration_minutes
        )
        with SessionFactory() as db:
            user = db.get(User, user_id)
            if user is None:
                raise NotFound("Пользователь не найден. Войдите заново.")
            if db.get(Category, category_id) is None:
                raise NotFound("Категория не найдена")

            lot = Lot(
                title=title,
                description=description,
                category_id=category_id,
                seller_id=user_id,
                start_price=start_price,
                step=step,
                ends_at=now_naive_utc() + timedelta(minutes=duration_minutes),
            )
            db.add(lot)
            db.commit()
            lot_id = lot.id
            snapshot = _enrich(_fetch_lot(db, lot_id))

        hub.notify()
        return snapshot

    @strawberry.mutation
    async def place_bid(self, user_id: int, lot_id: int, amount: int) -> LotType:
        if not 1 <= amount <= MAX_MONEY:
            raise RuleViolation("Сумма ставки вне допустимого диапазона")

        async with _bid_gate:
            with SessionFactory() as db:
                bidder = db.get(User, user_id)
                if bidder is None:
                    raise NotFound("Пользователь не найден. Войдите заново.")

                lot = _fetch_lot(db, lot_id)

                if lot.has_finished:
                    raise RuleViolation("Торги уже завершены")
                if lot.seller_id == user_id:
                    raise RuleViolation("Нельзя делать ставку на собственный лот")
                leader = lot.current_leader
                if leader is not None and leader.id == user_id:
                    raise RuleViolation("Ваша ставка уже лидирует")
                if amount < lot.min_next_bid:
                    raise RuleViolation(f"Минимальная ставка: {lot.min_next_bid} ₽")

                db.add(Bid(lot_id=lot_id, user_id=user_id, amount=amount))
                db.commit()
                snapshot = _enrich(_fetch_lot(db, lot_id))

        hub.notify()
        return snapshot


schema = strawberry.Schema(query=Query, mutation=Mutation)
router = GraphQLRouter(schema, graphql_ide="graphiql")