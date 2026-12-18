FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Зависимости ставим отдельным слоем: при изменении кода они не пересобираются
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Не root. /data это папка под том с базой, владельцем делаем пользователя app
RUN useradd --create-home app && mkdir /data && chown app /data
USER app

EXPOSE 8000

# Миграции, сид (админ и тестовые плейлисты, повторный запуск ничего не дублирует), затем сервер
CMD ["sh", "-c", "alembic upgrade head && python seed.py && exec uvicorn main:app --host 0.0.0.0 --port 8000"]
