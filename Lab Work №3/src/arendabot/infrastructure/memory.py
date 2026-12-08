# реализации интерфейсов в памяти для тестов и demo.py
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional

from arendabot.application.dto import MeterInfo, NewReading, ReadingAcceptedEvent, RecognitionResult
from arendabot.domain.readings import ReadingHistory


@dataclass
class InMemoryDb:
    meters: Dict[int, MeterInfo] = field(default_factory=dict)
    tenants: Dict[int, set] = field(default_factory=dict)  # contract_id -> {tenant_id}
    readings: List[NewReading] = field(default_factory=list)
    obligations: Dict[tuple, str] = field(default_factory=dict)  # (contract_id, period) -> status
    committed: int = 0


class InMemoryMeterQueries:
    def __init__(self, db: InMemoryDb):
        self._db = db

    async def get_for_tenant(self, meter_id, tenant_id) -> Optional[MeterInfo]:
        meter = self._db.meters.get(meter_id)
        if meter is None or tenant_id not in self._db.tenants.get(meter.contract_id, set()):
            return None
        return meter

    async def count_without_reading(self, property_id, period) -> int:
        done = {r.meter_id for r in self._db.readings if r.period == period}
        return sum(1 for m in self._db.meters.values()
                   if m.property_id == property_id and m.meter_id not in done)


class InMemoryReadingStore:
    def __init__(self, db: InMemoryDb):
        self._db = db

    async def history(self, meter_id, before: date, depth) -> ReadingHistory:
        rows = sorted((r for r in self._db.readings if r.meter_id == meter_id and r.period < before),
                      key=lambda r: r.period, reverse=True)[:depth]
        if not rows:
            return ReadingHistory()
        return ReadingHistory(previous=rows[0].value,
                              recent_consumptions=tuple(r.consumption for r in rows if r.consumption > 0))

    async def add(self, reading: NewReading) -> int:
        self._db.readings = [r for r in self._db.readings
                             if not (r.meter_id == reading.meter_id and r.period == reading.period)]
        self._db.readings.append(reading)
        return len(self._db.readings)


class InMemoryObligationStore:
    def __init__(self, db: InMemoryDb):
        self._db = db

    async def complete_meter_readings(self, contract_id, period) -> bool:
        key = (contract_id, period)
        if self._db.obligations.get(key) in ("pending", "overdue"):
            self._db.obligations[key] = "done"
            return True
        return False


class InMemoryTransaction:
    def __init__(self, db: InMemoryDb):
        self._db = db

    async def commit(self) -> None:
        self._db.committed += 1


class InMemoryFileStorage:
    def __init__(self):
        self.objects: Dict[str, bytes] = {}

    async def put(self, key, data, content_type) -> str:
        self.objects[key] = data
        return key


class FakeRecognizer:
    """Возвращает заранее заданный ответ по содержимому фото; неизвестное фото — «не распознано»."""

    def __init__(self, answers: Dict[bytes, RecognitionResult]):
        self._answers = answers

    async def recognize(self, photo: bytes) -> RecognitionResult:
        return self._answers.get(photo, RecognitionResult.failed())


class RecordingEventPublisher:
    def __init__(self):
        self.events: List[ReadingAcceptedEvent] = []

    async def publish(self, event) -> None:
        self.events.append(event)
