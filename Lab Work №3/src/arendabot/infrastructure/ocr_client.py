# клиент сервиса распознавания показаний по фото
from __future__ import annotations

import logging
from decimal import Decimal, InvalidOperation

import httpx

from arendabot.application.dto import RecognitionResult

log = logging.getLogger(__name__)


class HttpOcrClient:
    """Реализация MeterRecognizer поверх HTTP API распознавания."""

    def __init__(self, client: httpx.AsyncClient, url: str, timeout_s: float = 5.0):
        self._client = client
        self._url = url
        self._timeout = timeout_s  # NFR-04: распознавание ≤ 5 с

    async def recognize(self, photo: bytes) -> RecognitionResult:
        try:
            response = await self._client.post(
                self._url,
                files={"image": ("meter.jpg", photo, "image/jpeg")},
                timeout=self._timeout,
            )
            response.raise_for_status()
            data = response.json()
            raw = data.get("value")
            value = Decimal(str(raw)) if raw is not None else None
            confidence = min(max(float(data.get("confidence", 0.0)), 0.0), 1.0)
            return RecognitionResult(value=value, confidence=confidence)
        except (httpx.HTTPError, ValueError, InvalidOperation) as err:
            # Контракт порта: сбой распознавания — не исключение, а «не распознано».
            log.warning("OCR failed: %s", err)
            return RecognitionResult.failed()
