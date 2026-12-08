# UC-08: приём показаний счётчика (FR-08, FR-09, FR-10)
from __future__ import annotations

from datetime import date
from typing import Callable, Union
from uuid import uuid4

from arendabot.application.dto import (
    MeterInfo,
    NeedsManualInput,
    NewReading,
    PhotoRecognized,
    ReadingAccepted,
    ReadingAcceptedEvent,
    RecognizePhotoCommand,
    SubmitReadingCommand,
)
from arendabot.application.errors import MeterNotFound, ReadingRejected
from arendabot.application.ports import (
    EventPublisher,
    FileStorage,
    MeterQueries,
    MeterRecognizer,
    ObligationStore,
    ReadingStore,
    Transaction,
)
from arendabot.domain.billing import BillingCalculator
from arendabot.domain.readings import ReadingValidator

HISTORY_DEPTH = 6  # сколько прошлых периодов нужно правилам


def month_start(day: date) -> date:
    return day.replace(day=1)


class MeterReadingService:
    def __init__(
        self,
        *,
        meters: MeterQueries,
        readings: ReadingStore,
        obligations: ObligationStore,
        files: FileStorage,
        recognizer: MeterRecognizer,
        validator: ReadingValidator,
        billing: BillingCalculator,
        events: EventPublisher,
        tx: Transaction,
        min_confidence: float = 0.8,
        today: Callable[[], date] = date.today,
    ):
        self._meters = meters
        self._readings = readings
        self._obligations = obligations
        self._files = files
        self._recognizer = recognizer
        self._validator = validator
        self._billing = billing
        self._events = events
        self._tx = tx
        self._min_confidence = min_confidence
        self._today = today

    async def recognize_photo(
        self, cmd: RecognizePhotoCommand
    ) -> Union[PhotoRecognized, NeedsManualInput]:
        """Шаги 3–5 UC-08: сохранить фото, распознать, предложить значение."""
        meter = await self._meter(cmd.meter_id, cmd.tenant_id)
        key = f"meters/{meter.property_id}/{meter.meter_id}/{uuid4().hex}.jpg"
        await self._files.put(key, cmd.photo, cmd.content_type)

        result = await self._recognizer.recognize(cmd.photo)
        if result.value is None or result.confidence < self._min_confidence:
            # NFR-04: при низкой уверенности число не подставляем
            return NeedsManualInput(photo_key=key, confidence=result.confidence)
        return PhotoRecognized(value=result.value, confidence=result.confidence, photo_key=key)

    async def submit_reading(self, cmd: SubmitReadingCommand) -> ReadingAccepted:
        """Шаги 6–8 UC-08: проверить, посчитать, сохранить, закрыть обязательство."""
        meter = await self._meter(cmd.meter_id, cmd.tenant_id)
        period = month_start(self._today())

        history = await self._readings.history(meter.meter_id, before=period, depth=HISTORY_DEPTH)
        check = self._validator.validate(cmd.value, history)
        if check.rejected:
            raise ReadingRejected(check.violations)

        charge = self._billing.charge(history.previous, cmd.value, meter.tariff)
        await self._readings.add(
            NewReading(
                meter_id=meter.meter_id,
                contract_id=meter.contract_id,
                period=period,
                value=cmd.value,
                consumption=charge.consumption,
                amount=charge.amount,
                source=cmd.source,
                is_anomaly=check.anomaly,
                submitted_by=cmd.tenant_id,
                photo_key=cmd.photo_key,
                confidence=cmd.confidence,
            )
        )
        completed = False
        if await self._meters.count_without_reading(meter.property_id, period) == 0:
            completed = await self._obligations.complete_meter_readings(meter.contract_id, period)
        await self._tx.commit()

        # Публикуем после фиксации, чтобы не уведомить о несохранённых данных.
        await self._events.publish(
            ReadingAcceptedEvent(
                landlord_id=meter.landlord_id,
                property_id=meter.property_id,
                meter_title=meter.title,
                value=cmd.value,
                consumption=charge.consumption,
                amount=charge.amount,
                is_anomaly=check.anomaly,
                obligation_completed=completed,
            )
        )
        return ReadingAccepted(
            meter_title=meter.title,
            value=cmd.value,
            consumption=charge.consumption,
            amount=charge.amount,
            is_anomaly=check.anomaly,
            obligation_completed=completed,
        )

    async def _meter(self, meter_id: int, tenant_id: int) -> MeterInfo:
        meter = await self._meters.get_for_tenant(meter_id, tenant_id)
        if meter is None:
            raise MeterNotFound(meter_id)
        return meter
