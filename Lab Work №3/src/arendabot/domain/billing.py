# расход и сумма по тарифу (FR-09)
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

KOPECK = Decimal("0.01")


def to_rubles(amount: Decimal) -> Decimal:
    """Округление до копеек по правилам бухгалтерии."""
    return amount.quantize(KOPECK, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Tariff:
    """Одноставочный тариф: рублей за единицу (м³, кВт·ч).

    YAGNI: многотарифные счётчики (день/ночь) и история изменения тарифов
    не поддерживаются — у целевой аудитории (A-02, A-06) их почти нет.
    """

    price_per_unit: Decimal


@dataclass(frozen=True)
class Charge:
    consumption: Decimal
    amount: Decimal


class BillingCalculator:
    def charge(self, previous: Optional[Decimal], current: Decimal, tariff: Tariff) -> Charge:
        if previous is None:
            # Первое (начальное) показание при заселении — расхода ещё нет.
            return Charge(consumption=Decimal("0"), amount=to_rubles(Decimal("0")))
        consumption = current - previous
        return Charge(consumption=consumption, amount=to_rubles(consumption * tariff.price_per_unit))
