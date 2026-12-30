import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

router = APIRouter()


class EventHub:

    def __init__(self, capacity: int = 4) -> None:
        self._capacity = capacity
        self._channels: list[asyncio.Queue[int]] = []
        self._revision: int = 0

    @property
    def revision(self) -> int:
        return self._revision

    def notify(self) -> None:
        self._revision += 1
        for channel in tuple(self._channels):
            self._push(channel, self._revision)

    def _push(self, channel: asyncio.Queue[int], payload: int) -> None:
        if channel.full():
            try:
                channel.get_nowait()
            except asyncio.QueueEmpty:
                pass
        try:
            channel.put_nowait(payload)
        except asyncio.QueueFull:
            pass

    def subscribe(self) -> asyncio.Queue[int]:
        channel: asyncio.Queue[int] = asyncio.Queue(maxsize=self._capacity)
        self._channels.append(channel)
        return channel

    def unsubscribe(self, channel: asyncio.Queue[int]) -> None:
        try:
            self._channels.remove(channel)
        except ValueError:
            pass


hub = EventHub()


async def _event_stream() -> AsyncIterator[str]:
    channel = hub.subscribe()
    try:
        yield f": handshake revision={hub.revision}\n\n"
        while True:
            try:
                revision = await asyncio.wait_for(channel.get(), timeout=15.0)
                yield f"event: changed\ndata: {revision}\n\n"
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"
    finally:
        hub.unsubscribe(channel)


@router.get("/sse")
async def sse_endpoint() -> StreamingResponse:
    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )