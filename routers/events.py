import asyncio
import json
import queue

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from realtime import hub

router = APIRouter(prefix="/api", tags=["events"])


@router.get("/events", summary="Поток событий (Server-Sent Events)")
async def stream_events(request: Request):
    """Открывается один раз, сервер отправляет строки вида `event: ...` и `data: {...}`.
    Публичный: только сообщает, что плейлист изменился (id, название, автор)."""
    subscriber_id, subscriber = hub.subscribe()

    async def generator():
        try:
            yield "retry: 3000\n\n"  # браузер переподключится через 3 секунды, если связь оборвалась
            idle_ticks = 0
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = subscriber.get_nowait()
                except queue.Empty:
                    await asyncio.sleep(0.5)
                    idle_ticks += 1
                    if idle_ticks >= 30:  # примерно раз в 15 секунд, чтобы прокси не закрыли соединение
                        idle_ticks = 0
                        yield ": ping\n\n"
                    continue
                idle_ticks = 0
                yield f"event: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
        finally:
            hub.unsubscribe(subscriber_id)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
