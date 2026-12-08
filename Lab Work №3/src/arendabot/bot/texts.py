# тексты ответов бота
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

from arendabot.application.dto import ReadingAccepted

ASK_PHOTO = "Пришлите фото счётчика или введите показание числом."
NOT_RECOGNIZED = "Не получилось уверенно распознать фото. Введите показание числом или пришлите другое фото."
ENTER_MANUALLY = "Введите правильное показание числом."
NOT_A_NUMBER = "Это не похоже на число. Пример: 1234.5"
METER_NOT_FOUND = "Этот счётчик недоступен: возможно, договор завершён."


def recognized(value: Decimal) -> str:
    return f"Распознано: {value}. Верно?"


def rejected(violations) -> str:
    reasons = "\n".join(f"• {v.message}" for v in violations)
    return f"Показание не принято:\n{reasons}\nПроверьте и введите число ещё раз."


def accepted(r: ReadingAccepted) -> str:
    lines = [f"✅ «{r.meter_title}»: {r.value} принято.",
             f"Расход: {r.consumption}, к оплате: {r.amount} ₽."]
    if r.is_anomaly:
        lines.append("Расход заметно выше обычного — арендодатель получит уведомление.")
    if r.obligation_completed:
        lines.append("Все показания за месяц переданы. Спасибо!")
    return "\n".join(lines)


def parse_number(text: str) -> Optional[Decimal]:
    try:
        value = Decimal(text.strip().replace(",", ".").replace(" ", ""))
    except InvalidOperation:
        return None
    return value if value.is_finite() else None
