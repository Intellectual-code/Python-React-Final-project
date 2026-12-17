# services/connection_manager.py
import asyncio
from collections import defaultdict
from fastapi import WebSocket


class ConnectionManager:
    """Три реестра: комнаты лотов, общий фид, сокеты по пользователям (targeted)."""

    def __init__(self):
        self.lot_rooms: dict[int, set[WebSocket]] = defaultdict(set)
        self.feed: set[WebSocket] = set()
        self.user_sockets: dict[int, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket, *, lot_id: int | None = None,
                      user_id: int | None = None):
        await ws.accept()
        async with self._lock:
            if lot_id is not None:
                self.lot_rooms[lot_id].add(ws)
            else:
                self.feed.add(ws)
            if user_id is not None:
                self.user_sockets[user_id].add(ws)

    async def disconnect(self, ws: WebSocket):
        async with self._lock:
            self.feed.discard(ws)
            for room in self.lot_rooms.values():
                room.discard(ws)
            for socks in self.user_sockets.values():
                socks.discard(ws)

    async def _send_many(self, targets: list[WebSocket], message: dict):
        for ws in targets:
            try:
                await ws.send_json(message)
            except Exception:
                await self.disconnect(ws)      # мёртвые соединения убираем сразу

    async def send_to_lot(self, lot_id: int, message: dict):
        async with self._lock:
            targets = list(self.lot_rooms.get(lot_id, ()))
        await self._send_many(targets, message)

    async def broadcast(self, message: dict):
        async with self._lock:
            targets = list(self.feed)
        await self._send_many(targets, message)

    async def send_to_user(self, user_id: int, message: dict):
        """Личные уведомления — отдельно от broadcast (тема 5.3)."""
        async with self._lock:
            targets = list(self.user_sockets.get(user_id, ()))
        await self._send_many(targets, message)


manager = ConnectionManager()   # singleton на всё приложение