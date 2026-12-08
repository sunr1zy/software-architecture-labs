# хендлеры aiogram для передачи показаний
# meter_service и tenant_id приходят из ServiceMiddleware в bootstrap.py
from __future__ import annotations

from decimal import Decimal

from aiogram import Bot, F, Router
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from arendabot.application.dto import (
    NeedsManualInput,
    ReadingSource,
    RecognizePhotoCommand,
    SubmitReadingCommand,
)
from arendabot.application.errors import MeterNotFound, ReadingRejected
from arendabot.application.meter_reading_service import MeterReadingService
from arendabot.bot import texts

router = Router(name="meter_readings")


class ReadingFlow(StatesGroup):
    waiting_photo = State()
    confirming = State()
    manual_input = State()


class StartReading(CallbackData, prefix="meter"):
    meter_id: int


class Confirm(CallbackData, prefix="mr"):
    ok: bool


def confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Верно", callback_data=Confirm(ok=True).pack()),
        InlineKeyboardButton(text="Исправить", callback_data=Confirm(ok=False).pack()),
    ]])


@router.callback_query(StartReading.filter())
async def ask_photo(callback: CallbackQuery, callback_data: StartReading, state: FSMContext):
    await state.set_state(ReadingFlow.waiting_photo)
    await state.set_data({"meter_id": callback_data.meter_id})
    await callback.message.answer(texts.ASK_PHOTO)
    await callback.answer()


@router.message(ReadingFlow.waiting_photo, F.photo)
async def on_meter_photo(message: Message, state: FSMContext, bot: Bot,
                         meter_service: MeterReadingService, tenant_id: int):
    data = await state.get_data()
    photo = await bot.download(message.photo[-1])  # самое большое разрешение
    result = await meter_service.recognize_photo(
        RecognizePhotoCommand(tenant_id=tenant_id, meter_id=data["meter_id"], photo=photo.read()))

    await state.update_data(photo_key=result.photo_key)
    if isinstance(result, NeedsManualInput):
        await state.set_state(ReadingFlow.manual_input)
        await message.answer(texts.NOT_RECOGNIZED)
        return
    await state.update_data(value=str(result.value), confidence=result.confidence)
    await state.set_state(ReadingFlow.confirming)
    await message.answer(texts.recognized(result.value), reply_markup=confirm_keyboard())


@router.callback_query(ReadingFlow.confirming, Confirm.filter(F.ok))
async def on_confirm(callback: CallbackQuery, state: FSMContext,
                     meter_service: MeterReadingService, tenant_id: int):
    data = await state.get_data()
    await callback.answer()
    await _submit_and_reply(callback.message, state, meter_service, SubmitReadingCommand(
        tenant_id=tenant_id, meter_id=data["meter_id"], value=Decimal(data["value"]),
        source=ReadingSource.PHOTO, photo_key=data["photo_key"], confidence=data["confidence"]))


@router.callback_query(ReadingFlow.confirming, Confirm.filter(~F.ok))
async def on_fix(callback: CallbackQuery, state: FSMContext):
    await state.set_state(ReadingFlow.manual_input)
    await callback.message.answer(texts.ENTER_MANUALLY)
    await callback.answer()


@router.message(ReadingFlow.waiting_photo, F.text)
@router.message(ReadingFlow.manual_input, F.text)
async def on_manual_value(message: Message, state: FSMContext,
                          meter_service: MeterReadingService, tenant_id: int):
    value = texts.parse_number(message.text)
    if value is None:
        await message.answer(texts.NOT_A_NUMBER)
        return
    data = await state.get_data()
    await _submit_and_reply(message, state, meter_service, SubmitReadingCommand(
        tenant_id=tenant_id, meter_id=data["meter_id"], value=value,
        source=ReadingSource.MANUAL, photo_key=data.get("photo_key")))


async def _submit_and_reply(message: Message, state: FSMContext,
                            service: MeterReadingService, cmd: SubmitReadingCommand) -> None:
    """Общий конец обоих путей — «подтвердил распознанное» и «ввёл вручную» (DRY)."""
    try:
        result = await service.submit_reading(cmd)
    except ReadingRejected as err:
        await state.set_state(ReadingFlow.manual_input)
        await message.answer(texts.rejected(err.violations))
        return
    except MeterNotFound:
        await state.clear()
        await message.answer(texts.METER_NOT_FOUND)
        return
    await state.clear()
    await message.answer(texts.accepted(result))
