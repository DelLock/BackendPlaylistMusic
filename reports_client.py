"""Обращение ко второму сервису (reports) по HTTP. Адрес берётся из REPORTS_URL, в compose это имя сервиса."""
import json
import logging
import os
import urllib.error
import urllib.request

from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv()

logger = logging.getLogger("api")

REPORTS_URL = os.getenv("REPORTS_URL", "http://127.0.0.1:8001").rstrip("/")
TIMEOUT_SECONDS = 3


def render_report(payload: dict) -> dict:
    request = urllib.request.Request(
        REPORTS_URL + "/render",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError) as exc:
        # URLError, таймаут, обрыв связи и ответ 4xx/5xx от reports (всё это OSError) или битый JSON.
        # Основной сервис исправен, сломался сосед, поэтому 503, а не 500
        logger.warning("reports service failed: %s", exc)
        raise HTTPException(status_code=503, detail="Reports service is unavailable")
