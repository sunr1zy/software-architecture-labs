# интерфейсы, через которые сервис ходит в БД, S3, OCR и очередь
from __future__ import annotations

from datetime import date
from typing import Optional, Protocol

from arendabot.application.dto import MeterInfo, NewReading, ReadingAcceptedEvent, RecognitionResult
from arendabot.domain.readings import ReadingHistory


class MeterRecognizer(Protocol):
    async def recognize(self, photo: bytes) -> RecognitionResult:
        """Распознать показание по фото.

        Контракт для всех реализаций (LSP): не бросает исключений ни при плохом
        фото, ни при недоступности сервиса — возвращает RecognitionResult.failed();
        confidence всегда в диапазоне [0; 1].
        """


class FileStorage(Protocol):
    async def put(self, key: str, data: bytes, content_type: str) -> str:
        """Сохранить файл, вернуть ключ хранилища."""


class MeterQueries(Protocol):
    async def get_for_tenant(self, meter_id: int, tenant_id: int) -> Optional[MeterInfo]: ...

    async def count_without_reading(self, property_id: int, period: date) -> int: ...


class ReadingStore(Protocol):
    async def history(self, meter_id: int, before: date, depth: int) -> ReadingHistory: ...

    async def add(self, reading: NewReading) -> int: ...


class ObligationStore(Protocol):
    async def complete_meter_readings(self, contract_id: int, period: date) -> bool: ...


class EventPublisher(Protocol):
    async def publish(self, event: ReadingAcceptedEvent) -> None: ...


class Transaction(Protocol):
    async def commit(self) -> None: ...
