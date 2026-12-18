import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Настройки для тестов задаём до импорта приложения: база во временном файле, без Redis
os.environ["DATABASE_URL"] = "sqlite:///./test_api.db"
os.environ["JWT_SECRET"] = "test-secret-test-secret-test-secret-12"
os.environ["REDIS_URL"] = ""

import pytest
from fastapi.testclient import TestClient

import models  # noqa: F401  нужно, чтобы таблицы попали в Base.metadata
from database import Base, engine
from main import app
from security import login_limiter


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    login_limiter.clear()
    with TestClient(app) as test_client:
        yield test_client
