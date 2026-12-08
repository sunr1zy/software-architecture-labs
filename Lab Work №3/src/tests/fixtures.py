# тестовые данные и сборка сервиса на in-memory адаптерах
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from arendabot.application.dto import MeterInfo, NewReading, ReadingSource, RecognitionResult
from arendabot.application.meter_reading_service import MeterReadingService
from arendabot.domain.billing import BillingCalculator, Tariff
from arendabot.domain.readings import default_validator
from arendabot.infrastructure.memory import (
    FakeRecognizer,
    InMemoryDb,
    InMemoryFileStorage,
    InMemoryMeterQueries,
    InMemoryObligationStore,
    InMemoryReadingStore,
    InMemoryTransaction,
    RecordingEventPublisher,
)

TODAY = date(2026, 12, 15)
PERIOD = date(2026, 12, 1)
TENANT, STRANGER, LANDLORD = 10, 99, 1
COLD_WATER, ELECTRICITY = 101, 102
CONTRACT, PROPERTY = 7, 3

GOOD_PHOTO = b"photo-cold-water"
BLURRY_PHOTO = b"photo-blurry"


@dataclass
class World:
    service: MeterReadingService
    db: InMemoryDb
    files: InMemoryFileStorage
    events: RecordingEventPublisher


def make_world() -> World:
    db = InMemoryDb()
    for meter_id, title, price in ((COLD_WATER, "Холодная вода", "50.93"),
                                   (ELECTRICITY, "Электричество", "6.43")):
        db.meters[meter_id] = MeterInfo(meter_id, PROPERTY, CONTRACT, LANDLORD, title,
                                        Tariff(Decimal(price)))
    db.tenants[CONTRACT] = {TENANT}
    db.obligations[(CONTRACT, PERIOD)] = "pending"

    # История за август–ноябрь: август — начальные показания, дальше вода 5 м³/мес, свет 150 кВт·ч/мес
    history = ((8, "115", "11850"), (9, "120", "12000"), (10, "125", "12150"), (11, "130", "12300"))
    for month, water, power in history:
        for meter_id, value, usual in ((COLD_WATER, water, "5"), (ELECTRICITY, power, "150")):
            db.readings.append(NewReading(
                meter_id=meter_id, contract_id=CONTRACT, period=date(2026, month, 1),
                value=Decimal(value), consumption=Decimal("0" if month == 8 else usual),
                amount=Decimal("0"), source=ReadingSource.MANUAL, is_anomaly=False,
                submitted_by=TENANT))

    files = InMemoryFileStorage()
    events = RecordingEventPublisher()
    recognizer = FakeRecognizer({
        GOOD_PHOTO: RecognitionResult(Decimal("135.42"), 0.97),
        BLURRY_PHOTO: RecognitionResult(Decimal("1"), 0.31),
    })
    service = MeterReadingService(
        meters=InMemoryMeterQueries(db), readings=InMemoryReadingStore(db),
        obligations=InMemoryObligationStore(db), files=files, recognizer=recognizer,
        validator=default_validator(), billing=BillingCalculator(), events=events,
        tx=InMemoryTransaction(db), min_confidence=0.8, today=lambda: TODAY,
    )
    return World(service, db, files, events)
