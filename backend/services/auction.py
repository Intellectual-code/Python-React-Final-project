# services/auction.py
import asyncio
from database import SessionLocal
from models import Lot, Bid
from services.connection_manager import manager
from utils import utcnow, iso


def lot_payload(lot: Lot) -> dict:
    return {
        "id": lot.id, "title": lot.title,
        "current_price": lot.current_price, "min_step": lot.min_step,
        "ends_at": iso(lot.ends_at), "status": lot.status,
        "winner_id": lot.winner_id,
        "winner_name": lot.winner.username if lot.winner else None,
        "bids": [{"id": b.id, "amount": b.amount, "bidder": b.bidder.username,
                  "created_at": iso(b.created_at)} for b in lot.bids[:10]],
    }


class AuctionService:
    def __init__(self):
        self._lot_locks: dict[int, asyncio.Lock] = {}
        self._guard = asyncio.Lock()

    async def _lock_for(self, lot_id: int) -> asyncio.Lock:
        async with self._guard:
            return self._lot_locks.setdefault(lot_id, asyncio.Lock())

    async def place_bid(self, lot_id: int, user_id: int, amount: float):
        # БОНУС: per-lot asyncio.Lock сериализует одновременные ставки.
        # SQLite не умеет SELECT ... FOR UPDATE, поэтому блокировка на уровне приложения.
        lock = await self._lock_for(lot_id)
        async with lock:
            with SessionLocal() as s:
                lot = s.get(Lot, lot_id)
                if lot is None:
                    raise ValueError("Лот не найден")
                if lot.status != "active" or lot.ends_at <= utcnow():
                    raise ValueError("Торги по этому лоту завершены")
                if user_id == lot.seller_id:
                    raise ValueError("Нельзя ставить на свой лот")

                top = lot.bids[0] if lot.bids else None
                min_allowed = lot.current_price + lot.min_step if top else lot.start_price
                if amount < min_allowed:
                    raise ValueError(f"Ставка слишком низкая. Минимум: {min_allowed:.2f}")

                bid = Bid(lot_id=lot_id, bidder_id=user_id, amount=amount)
                lot.current_price = amount
                s.add(bid)
                s.commit()
                bids_count = s.query(Bid).filter(Bid.lot_id == lot_id).count()

                # Рассылка ВНУТРИ блокировки → порядок событий = порядок ставок
                await manager.send_to_lot(lot_id, {
                    "type": "new_bid", "lot_id": lot_id,
                    "current_price": lot.current_price,
                    "bid": {"id": bid.id, "amount": bid.amount, "bidder_id": user_id,
                            "bidder": bid.bidder.username, "created_at": iso(bid.created_at)},
                })
                await manager.broadcast({
                    "type": "price_update", "lot_id": lot_id,
                    "current_price": lot.current_price, "bids_count": bids_count,
                })
                if top and top.bidder_id != user_id:
                    await manager.send_to_user(top.bidder_id, {
                        "type": "outbid", "lot_id": lot_id,
                        "lot_title": lot.title, "new_price": amount,
                    })

    async def finisher_loop(self):
        """Фоновая задача: закрывает торги, определяет победителя, рассылает события."""
        while True:
            await asyncio.sleep(1)
            events = []
            with SessionLocal() as s:
                due = s.query(Lot).filter(Lot.status == "active",
                                          Lot.ends_at <= utcnow()).all()
                for lot in due:
                    lot.status = "finished"
                    top = lot.bids[0] if lot.bids else None
                    lot.winner_id = top.bidder_id if top else None
                    events.append({"lot_id": lot.id, "title": lot.title,
                                   "final_price": lot.current_price,
                                   "winner_id": lot.winner_id,
                                   "winner_name": top.bidder.username if top else None})
                s.commit()
            for ev in events:
                await manager.send_to_lot(ev["lot_id"], {"type": "lot_finished", **ev})
                await manager.broadcast({"type": "lot_finished", **ev})
                if ev["winner_id"]:
                    await manager.send_to_user(ev["winner_id"], {"type": "auction_won", **ev})


auction = AuctionService()