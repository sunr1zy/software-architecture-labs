# сборка зависимостей и запуск бота
# python -m arendabot.bootstrap (нужны переменные окружения и пакеты из requirements.txt)
from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass

import aio_pika
import aioboto3
import httpx
from aiogram import BaseMiddleware, Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from arendabot.application.meter_reading_service import MeterReadingService
from arendabot.bot.meter_handlers import router as meter_router
from arendabot.domain.billing import BillingCalculator
from arendabot.domain.readings import default_validator
from arendabot.infrastructure.db.repositories import (
    SqlMeterQueries,
    SqlObligationStore,
    SqlReadingStore,
    SqlTransaction,
)
from arendabot.infrastructure.db.tables import users
from arendabot.infrastructure.event_publisher import AmqpEventPublisher
from arendabot.infrastructure.file_storage import S3FileStorage
from arendabot.infrastructure.ocr_client import HttpOcrClient


@dataclass(frozen=True)
class Settings:
    bot_token: str
    webhook_url: str
    database_url: str
    redis_url: str
    amqp_url: str
    s3_endpoint: str
    s3_bucket: str
    ocr_url: str
    ocr_min_confidence: float = 0.8

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        return cls(
            bot_token=env["BOT_TOKEN"], webhook_url=env["WEBHOOK_URL"],
            database_url=env["DATABASE_URL"], redis_url=env["REDIS_URL"],
            amqp_url=env["AMQP_URL"], s3_endpoint=env["S3_ENDPOINT"],
            s3_bucket=env["S3_BUCKET"], ocr_url=env["OCR_URL"],
            ocr_min_confidence=float(env.get("OCR_MIN_CONFIDENCE", "0.8")),
        )


@dataclass(frozen=True)
class SharedAdapters:
    """Адаптеры, живущие всё время работы процесса (в отличие от сессии БД)."""

    files: S3FileStorage
    recognizer: HttpOcrClient
    events: AmqpEventPublisher
    min_confidence: float


class ServiceMiddleware(BaseMiddleware):
    """На каждое обновление: открыть сессию БД, собрать сервис, найти пользователя."""

    def __init__(self, sessionmaker: async_sessionmaker, shared: SharedAdapters):
        self._sessionmaker = sessionmaker
        self._shared = shared

    async def __call__(self, handler, event, data):
        async with self._sessionmaker() as session:
            data["tenant_id"] = (await session.execute(
                select(users.c.id).where(users.c.telegram_id == event.from_user.id)
            )).scalar_one_or_none()
            data["meter_service"] = MeterReadingService(
                meters=SqlMeterQueries(session),
                readings=SqlReadingStore(session),
                obligations=SqlObligationStore(session),
                tx=SqlTransaction(session),
                files=self._shared.files,
                recognizer=self._shared.recognizer,
                events=self._shared.events,
                validator=default_validator(),
                billing=BillingCalculator(),
                min_confidence=self._shared.min_confidence,
            )
            return await handler(event, data)


async def build_dispatcher(settings: Settings) -> Dispatcher:
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    amqp = await aio_pika.connect_robust(settings.amqp_url)
    channel = await amqp.channel()
    await channel.declare_queue("notifications", durable=True)

    shared = SharedAdapters(
        files=S3FileStorage(aioboto3.Session(), settings.s3_bucket, settings.s3_endpoint),
        recognizer=HttpOcrClient(httpx.AsyncClient(), settings.ocr_url),
        events=AmqpEventPublisher(channel),
        min_confidence=settings.ocr_min_confidence,
    )
    middleware = ServiceMiddleware(async_sessionmaker(engine, expire_on_commit=False), shared)
    meter_router.message.outer_middleware(middleware)
    meter_router.callback_query.outer_middleware(middleware)

    dp = Dispatcher(storage=RedisStorage.from_url(settings.redis_url))
    dp.include_router(meter_router)
    return dp


async def run() -> None:
    settings = Settings.from_env()
    bot = Bot(settings.bot_token)
    dp = await build_dispatcher(settings)

    app = web.Application()
    SimpleRequestHandler(dispatcher=dp, bot=bot).register(app, path="/webhook")
    setup_application(app, dp, bot=bot)
    await bot.set_webhook(settings.webhook_url)

    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, port=int(os.environ.get("PORT", "8080"))).start()
    await asyncio.Event().wait()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
