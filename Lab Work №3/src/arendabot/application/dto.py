# команды, результаты и события для UC-08
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional

from arendabot.domain.billing import Tariff


class ReadingSource(str, Enum):
    PHOTO = "photo"
    MANUAL = "manual"


@dataclass(frozen=True)
class MeterInfo:
    """Счётчик, доступный арендатору по действующему договору."""

    meter_id: int
    property_id: int
    contract_id: int
    landlord_id: int
    title: str
    tariff: Tariff


@dataclass(frozen=True)
class RecognitionResult:
    value: Optional[Decimal]
    confidence: float

    @classmethod
    def failed(cls) -> "RecognitionResult":
        return cls(value=None, confidence=0.0)


# --- шаг 1: фото ---------------------------------------------------------

@dataclass(frozen=True)
class RecognizePhotoCommand:
    tenant_id: int
    meter_id: int
    photo: bytes
    content_type: str = "image/jpeg"


@dataclass(frozen=True)
class PhotoRecognized:
    value: Decimal
    confidence: float
    photo_key: str


@dataclass(frozen=True)
class NeedsManualInput:
    photo_key: str
    confidence: float


# --- шаг 2: подтверждение -------------------------------------------------

@dataclass(frozen=True)
class SubmitReadingCommand:
    tenant_id: int
    meter_id: int
    value: Decimal
    source: ReadingSource
    photo_key: Optional[str] = None
    confidence: Optional[float] = None


@dataclass(frozen=True)
class NewReading:
    """Что сохраняется в meter_readings."""

    meter_id: int
    contract_id: int
    period: date
    value: Decimal
    consumption: Decimal
    amount: Decimal
    source: ReadingSource
    is_anomaly: bool
    submitted_by: int
    photo_key: Optional[str] = None
    confidence: Optional[float] = None


@dataclass(frozen=True)
class ReadingAccepted:
    meter_title: str
    value: Decimal
    consumption: Decimal
    amount: Decimal
    is_anomaly: bool
    obligation_completed: bool


@dataclass(frozen=True)
class ReadingAcceptedEvent:
    """Событие для Notification Worker: уведомить арендодателя (с пометкой, если аномалия)."""

    landlord_id: int
    property_id: int
    meter_title: str
    value: Decimal
    consumption: Decimal
    amount: Decimal
    is_anomaly: bool
    obligation_completed: bool

    name = "reading_accepted"

    def to_payload(self) -> dict:
        return {"type": self.name, **{k: str(v) if isinstance(v, Decimal) else v
                                      for k, v in asdict(self).items()}}
