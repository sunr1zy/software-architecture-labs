# публикация событий в RabbitMQ для Notification Worker
from __future__ import annotations

import json

import aio_pika

from arendabot.application.dto import ReadingAcceptedEvent


class AmqpEventPublisher:
    def __init__(self, channel: aio_pika.abc.AbstractChannel, routing_key: str = "notifications"):
        self._channel = channel
        self._routing_key = routing_key

    async def publish(self, event: ReadingAcceptedEvent) -> None:
        message = aio_pika.Message(
            body=json.dumps(event.to_payload(), ensure_ascii=False).encode("utf-8"),
            content_type="application/json",
            type=event.name,
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,  # NFR-01: не теряется при перезапуске
        )
        await self._channel.default_exchange.publish(message, routing_key=self._routing_key)
