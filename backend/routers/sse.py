import asyncio

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

router = APIRouter()
subscribers: set[asyncio.Queue] = set()


def publish():
    for queue in subscribers:
        queue.put_nowait("update")


async def stream():
    queue = asyncio.Queue()
    subscribers.add(queue)
    try:
        yield "data: connected\n\n"
        while True:
            try:
                yield f"data: {await asyncio.wait_for(queue.get(), 15)}\n\n"
            except asyncio.TimeoutError:
                yield ": ping\n\n"
    finally:
        subscribers.discard(queue)


@router.get("/sse")
async def sse():
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
