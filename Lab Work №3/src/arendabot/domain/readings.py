# проверки показаний счётчика (FR-08)
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Optional, Sequence


class Severity(str, Enum):
    REJECT = "reject"  # показание не принимается, арендатора просят исправить
    FLAG = "flag"      # показание принимается, но помечается как аномалия


@dataclass(frozen=True)
class Violation:
    code: str
    severity: Severity
    message: str


@dataclass(frozen=True)
class ReadingHistory:
    """То, что правилам нужно знать о прошлом счётчика."""

    previous: Optional[Decimal] = None
    recent_consumptions: tuple = ()  # расход за последние периоды, Decimal


class ReadingRule(ABC):
    """Одно правило проверки. Новое правило — новый подкласс, валидатор не меняется (OCP)."""

    @abstractmethod
    def check(self, value: Decimal, history: ReadingHistory) -> Optional[Violation]:
        """Вернуть нарушение или None. Не бросает исключений и не меняет history."""


class NotNegative(ReadingRule):
    def check(self, value, history):
        if value < 0:
            return Violation("negative", Severity.REJECT, "Показание не может быть отрицательным")
        return None


class NotLessThanPrevious(ReadingRule):
    """FR-08: система не принимает показание, меньшее предыдущего."""

    def check(self, value, history):
        if history.previous is not None and value < history.previous:
            return Violation(
                "less_than_previous",
                Severity.REJECT,
                f"Показание {value} меньше предыдущего ({history.previous})",
            )
        return None


class ConsumptionSpike(ReadingRule):
    """Расход сильно выше обычного: принять, но пометить и предупредить арендодателя.

    KISS: «обычный» расход — простое среднее за последние периоды, без статистических моделей.
    """

    def __init__(self, factor: Decimal = Decimal("3"), min_periods: int = 3):
        self.factor = factor
        self.min_periods = min_periods

    def check(self, value, history):
        if history.previous is None or len(history.recent_consumptions) < self.min_periods:
            return None  # мало истории — не с чем сравнивать
        usual = sum(history.recent_consumptions) / len(history.recent_consumptions)
        consumption = value - history.previous
        if usual > 0 and consumption > usual * self.factor:
            return Violation(
                "consumption_spike",
                Severity.FLAG,
                f"Расход {consumption} более чем в {self.factor} раза выше среднего ({usual:.1f})",
            )
        return None


@dataclass(frozen=True)
class ValidationResult:
    violations: tuple = ()

    @property
    def rejected(self) -> bool:
        return any(v.severity is Severity.REJECT for v in self.violations)

    @property
    def anomaly(self) -> bool:
        return any(v.severity is Severity.FLAG for v in self.violations)


class ReadingValidator:
    """Прогоняет показание через набор правил. Набор задаётся снаружи (OCP)."""

    def __init__(self, rules: Sequence[ReadingRule]):
        self._rules = tuple(rules)

    def validate(self, value: Decimal, history: ReadingHistory) -> ValidationResult:
        found = (rule.check(value, history) for rule in self._rules)
        return ValidationResult(tuple(v for v in found if v is not None))


def default_validator() -> ReadingValidator:
    return ReadingValidator([NotNegative(), NotLessThanPrevious(), ConsumptionSpike()])
