import logging
import os
import sys
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from routers import auth, events, playlists

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

# Страница не выполняет inline-скрипты: script-src только со своего сайта, без 'unsafe-inline'
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
)

# Какие адреса страниц могут обращаться к API: сам бэкенд и dev-сервер на порту 5173
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:8000,http://127.0.0.1:8000,http://localhost:8080,http://127.0.0.1:8080,"
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

app = FastAPI(title="Music Playlist API")

# ---------- Лог каждого запроса: "GET /api/playlists/7 404 1.3ms" ----------
logger = logging.getLogger("api")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)
    logger.propagate = False


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    logger.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code, elapsed_ms)
    return response


# ---------- Заголовки безопасности ----------
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    # браузер не угадывает тип содержимого и не исполняет текст как скрипт
    response.headers["X-Content-Type-Options"] = "nosniff"
    # CSP только для нашей страницы: Swagger UI (/docs) грузит скрипты с CDN и под такой политикой не откроется
    is_docs = request.url.path in ("/docs", "/redoc", "/docs/oauth2-redirect")
    if response.headers.get("content-type", "").startswith("text/html") and not is_docs:
        response.headers["Content-Security-Policy"] = CSP
    return response


# ---------- CORS ----------
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


# ---------- Единый формат ошибок: {"error": "...", "field": "..."} ----------
@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    # loc выглядит как ("body", "name"); для битого JSON последний элемент число
    loc = [part for part in first["loc"] if part not in ("body", "query", "path")]
    field = loc[-1] if loc and isinstance(loc[-1], str) else "body"
    message = first["msg"].removeprefix("Value error, ")
    return JSONResponse(status_code=400, content={"error": message, "field": field})


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    # headers нужны для WWW-Authenticate (401) и Retry-After (429)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": str(exc.detail)},
        headers=getattr(exc, "headers", None),
    )


app.include_router(auth.router)
app.include_router(playlists.router)
app.include_router(events.router)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index_page():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health_check():
    return {"status": "ok"}
