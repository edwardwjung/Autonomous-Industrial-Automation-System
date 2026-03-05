from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Event:
    topic: str
    payload: Any
    ts: float


@dataclass
class EventBus:
    """Simple in-memory pub/sub event bus for local simulation."""

    _topics: dict[str, list[asyncio.Queue[Event]]] = field(default_factory=lambda: defaultdict(list))

    def subscribe(self, topic: str) -> asyncio.Queue[Event]:
        queue: asyncio.Queue[Event] = asyncio.Queue()
        self._topics[topic].append(queue)
        return queue

    async def publish(self, event: Event) -> None:
        for queue in self._topics.get(event.topic, []):
            await queue.put(event)
