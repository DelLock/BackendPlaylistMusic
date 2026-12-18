"""Получатель событий: слушает канал Redis и пишет каждое событие строкой в лог (stdout)."""
import os
import time

import redis

REDIS_URL = os.environ["REDIS_URL"]
CHANNEL = os.getenv("EVENTS_CHANNEL", "playlist-events")


def listen() -> None:
    client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    pubsub = client.pubsub()
    pubsub.subscribe(CHANNEL)
    print(f"notifier: подписан на канал {CHANNEL}", flush=True)
    for message in pubsub.listen():
        if message["type"] == "message":
            print(f"notifier: получено событие {message['data']}", flush=True)


if __name__ == "__main__":
    while True:
        try:
            listen()
        except redis.RedisError as exc:
            # Redis ещё не поднялся или перезапускается: ждём и подписываемся заново
            print(f"notifier: нет связи с Redis ({exc}), повтор через 2 секунды", flush=True)
            time.sleep(2)
