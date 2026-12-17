# routers/ws.py
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from database import SessionLocal
from models import Lot
from services.connection_manager import manager
from services.auction import lot_payload

router = APIRouter()


async def _serve(ws: WebSocket, lot_id: int | None, user_id: int | None):
    await manager.connect(ws, lot_id=lot_id, user_id=user_id)
    try:
        if lot_id is not None:                      # снапшот при подключении
            with SessionLocal() as s:
                lot = s.get(Lot, lot_id)
                if lot:
                    await ws.send_json({"type": "snapshot", "lot": lot_payload(lot)})
        while True:
            await ws.receive_text()                 # keepalive ("ping") от клиента
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(ws)


@router.websocket("/ws/lots/{lot_id}")
async def lot_ws(ws: WebSocket, lot_id: int, user_id: int | None = None):
    await _serve(ws, lot_id, user_id)


@router.websocket("/ws/feed")
async def feed_ws(ws: WebSocket, user_id: int | None = None):
    await _serve(ws, None, user_id)