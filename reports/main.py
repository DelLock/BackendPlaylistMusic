"""Второй сервис: собирает текстовый отчёт по плейлисту. Хранилища у него нет, только вычисления."""
import logging
import sys
import time
from typing import List

from fastapi import FastAPI, Request
from pydantic import BaseModel

app = FastAPI(title="Reports service")

logger = logging.getLogger("reports")
logger.setLevel(logging.INFO)
_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(logging.Formatter("%(message)s"))
logger.addHandler(_handler)
logger.propagate = False


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    logger.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code,
                (time.perf_counter() - start) * 1000)
    return response


class TrackIn(BaseModel):
    title: str
    artist: str
    duration: int


class RenderIn(BaseModel):
    name: str
    author: str
    tracks: List[TrackIn] = []


def fmt(seconds: int) -> str:
    minutes, secs = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


@app.post("/render")
def render(data: RenderIn):
    total = sum(t.duration for t in data.tracks)
    lines = [
        f"Плейлист «{data.name}», автор {data.author}",
        f"Треков: {len(data.tracks)}, общая длительность {fmt(total)}",
    ]
    for number, track in enumerate(data.tracks, start=1):
        lines.append(f"{number}. {track.artist} — {track.title} ({fmt(track.duration)})")
    return {
        "report": "\n".join(lines),
        "total_tracks": len(data.tracks),
        "total_duration": total,
        "total": fmt(total),
    }


@app.get("/health")
def health():
    return {"status": "ok"}
