# репозитории на SQLAlchemy, одна AsyncSession на апдейт
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import and_, case, exists, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from arendabot.application.dto import MeterInfo, NewReading
from arendabot.domain.billing import Tariff
from arendabot.domain.readings import ReadingHistory
from arendabot.infrastructure.db.tables import (
    contract_tenants,
    contracts,
    files,
    meter_readings,
    meters,
    obligations,
    properties,
)


class SqlMeterQueries:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get_for_tenant(self, meter_id: int, tenant_id: int) -> Optional[MeterInfo]:
        # NFR-03: счётчик виден только арендатору действующего договора на этот объект
        stmt = (
            select(meters.c.id, meters.c.property_id, meters.c.title, meters.c.tariff_rub,
                   contracts.c.id.label("contract_id"), properties.c.landlord_id)
            .join(properties, properties.c.id == meters.c.property_id)
            .join(contracts, and_(contracts.c.property_id == properties.c.id,
                                  contracts.c.status == "active"))
            .join(contract_tenants, and_(contract_tenants.c.contract_id == contracts.c.id,
                                         contract_tenants.c.tenant_id == tenant_id))
            .where(meters.c.id == meter_id, meters.c.is_active.is_(True))
        )
        row = (await self._session.execute(stmt)).one_or_none()
        if row is None:
            return None
        return MeterInfo(
            meter_id=row.id, property_id=row.property_id, contract_id=row.contract_id,
            landlord_id=row.landlord_id, title=row.title, tariff=Tariff(row.tariff_rub),
        )

    async def count_without_reading(self, property_id: int, period: date) -> int:
        has_reading = exists().where(meter_readings.c.meter_id == meters.c.id,
                                     meter_readings.c.period == period)
        stmt = select(func.count()).select_from(meters).where(
            meters.c.property_id == property_id, meters.c.is_active.is_(True), ~has_reading)
        return (await self._session.execute(stmt)).scalar_one()


class SqlReadingStore:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def history(self, meter_id: int, before: date, depth: int) -> ReadingHistory:
        stmt = (
            select(meter_readings.c.value, meter_readings.c.consumption)
            .where(meter_readings.c.meter_id == meter_id, meter_readings.c.period < before)
            .order_by(meter_readings.c.period.desc())
            .limit(depth)
        )
        rows = (await self._session.execute(stmt)).all()
        if not rows:
            return ReadingHistory()
        # Начальное показание (расход 0) в среднюю не включаем.
        recent = tuple(r.consumption for r in rows if r.consumption > 0)
        return ReadingHistory(previous=rows[0].value, recent_consumptions=recent)

    async def add(self, reading: NewReading) -> int:
        photo_file_id = None
        if reading.photo_key:
            photo_file_id = (await self._session.execute(
                insert(files).values(storage_key=reading.photo_key, kind="meter_photo",
                                     uploaded_by=reading.submitted_by).returning(files.c.id)
            )).scalar_one()

        obligation_id = (
            select(obligations.c.id)
            .where(obligations.c.contract_id == reading.contract_id,
                   obligations.c.period == reading.period,
                   obligations.c.kind == "meter_readings")
            .scalar_subquery()
        )
        values = dict(
            meter_id=reading.meter_id, obligation_id=obligation_id, period=reading.period,
            value=reading.value, consumption=reading.consumption, amount=reading.amount,
            source=reading.source.value, confidence=reading.confidence,
            is_anomaly=reading.is_anomaly, photo_file_id=photo_file_id,
            submitted_by=reading.submitted_by,
        )
        # Повторная передача за тот же период заменяет прежнее значение.
        stmt = pg_insert(meter_readings).values(**values)
        stmt = stmt.on_conflict_do_update(
            index_elements=[meter_readings.c.meter_id, meter_readings.c.period],
            set_={k: stmt.excluded[k] for k in values if k not in ("meter_id", "period")},
        ).returning(meter_readings.c.id)
        return (await self._session.execute(stmt)).scalar_one()


class SqlObligationStore:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def complete_meter_readings(self, contract_id: int, period: date) -> bool:
        stmt = (
            update(obligations)
            .where(obligations.c.contract_id == contract_id,
                   obligations.c.period == period,
                   obligations.c.kind == "meter_readings",
                   obligations.c.status.in_(("pending", "overdue")))
            .values(status=case((obligations.c.due_date >= func.current_date(), "done"),
                                else_="done_late"),
                    completed_at=func.now())
        )
        result = await self._session.execute(stmt)
        return result.rowcount > 0


class SqlTransaction:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def commit(self) -> None:
        await self._session.commit()
