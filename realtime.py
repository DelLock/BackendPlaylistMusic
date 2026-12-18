"""Рассылка событий подписчикам (SSE). Публикует любой эндпоинт, который меняет плейлисты."""
import queue
import threading
from typing import Dict

import cache


class EventHub:
    def __init__(self) -> None:
        self._subscribers: Dict[int, queue.Queue] = {}
        self._lock = threading.Lock()
        self._next_id = 0

    def subscribe(self) -> tuple:
        with self._lock:
            self._next_id += 1
            q: queue.Queue = queue.Queue(maxsize=100)
            self._subscribers[self._next_id] = q
            return self._next_id, q

    def unsubscribe(self, subscriber_id: int) -> None:
        with self._lock:
            self._subscribers.pop(subscriber_id, None)

    def publish(self, event: dict) -> None:
        with self._lock:
            queues = list(self._subscribers.values())
        for q in queues:
            try:
                q.put_nowait(event)
            except queue.Full:
                # медленный клиент не должен задерживать остальных: пропускаем событие
                pass


hub = EventHub()


def publish_playlist_change(action: str, playlist_id: int, name=None, author=None) -> None:
    # В событии есть название и автор: клиенту не нужен лишний запрос, чтобы показать, что изменилось
    event = {
        "type": "playlist_changed",
        "action": action,
        "playlist_id": playlist_id,
        "name": name,
        "author": author,
    }
    hub.publish(event)                           # открытые страницы (SSE)
    cache.delete_cached(cache.STATS_KEY)         # данные изменились, старая статистика недействительна
    cache.publish_event(event)                   # брокер: событие читает сервис notifier
