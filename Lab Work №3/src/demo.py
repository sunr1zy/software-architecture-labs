# прогон сценария UC-08 без внешних сервисов
# запуск из папки src: python demo.py
import asyncio
from decimal import Decimal

from arendabot.application.dto import (
    NeedsManualInput,
    ReadingSource,
    RecognizePhotoCommand,
    SubmitReadingCommand,
)
from arendabot.application.errors import ReadingRejected
from arendabot.bot import texts
from tests.fixtures import BLURRY_PHOTO, COLD_WATER, ELECTRICITY, GOOD_PHOTO, TENANT, make_world


def say(who: str, text: str) -> None:
    pad = " " * (len(who) + 2)
    print(f"{who}: " + text.replace("\n", "\n" + pad))


async def submit(service, meter_id, value, source, photo_key=None, confidence=None):
    try:
        result = await service.submit_reading(SubmitReadingCommand(
            TENANT, meter_id, Decimal(value), source, photo_key, confidence))
    except ReadingRejected as err:
        say("Бот", texts.rejected(err.violations))
        return False
    say("Бот", texts.accepted(result))
    return True


async def main() -> None:
    w = make_world()
    s = w.service

    print("=== UC-08. Счётчик «Холодная вода»: фото распознано уверенно ===")
    say("Арендатор", "[фото счётчика]")
    r = await s.recognize_photo(RecognizePhotoCommand(TENANT, COLD_WATER, GOOD_PHOTO))
    say("Бот", texts.recognized(r.value) + "   [Верно] [Исправить]")
    say("Арендатор", "[Верно]")
    await submit(s, COLD_WATER, r.value, ReadingSource.PHOTO, r.photo_key, r.confidence)

    print("\n=== Счётчик «Электричество»: фото нечёткое → ручной ввод ===")
    say("Арендатор", "[фото счётчика]")
    r = await s.recognize_photo(RecognizePhotoCommand(TENANT, ELECTRICITY, BLURRY_PHOTO))
    assert isinstance(r, NeedsManualInput)
    say("Бот", texts.NOT_RECOGNIZED)
    say("Арендатор", "1230")
    await submit(s, ELECTRICITY, "1230", ReadingSource.MANUAL, r.photo_key)   # alt: меньше прошлого
    say("Арендатор", "13300")
    await submit(s, ELECTRICITY, "13300", ReadingSource.MANUAL, r.photo_key)  # принято, аномалия

    print("\n=== Что ушло в очередь notifications для арендодателя ===")
    for event in w.events.events:
        print(event.to_payload())
    print(f"\nФайлов в хранилище: {len(w.files.objects)}, фиксаций транзакции: {w.db.committed}")


if __name__ == "__main__":
    asyncio.run(main())
