import unittest
from decimal import Decimal

from arendabot.domain.billing import BillingCalculator, Tariff
from arendabot.domain.readings import (
    ConsumptionSpike,
    NotLessThanPrevious,
    ReadingHistory,
    ReadingRule,
    ReadingValidator,
    Severity,
    Violation,
    default_validator,
)

HISTORY = ReadingHistory(previous=Decimal("130"), recent_consumptions=(Decimal("5"),) * 3)


class BillingTest(unittest.TestCase):
    def test_consumption_and_amount_rounded_to_kopecks(self):
        charge = BillingCalculator().charge(Decimal("130"), Decimal("135.42"), Tariff(Decimal("50.93")))
        self.assertEqual(charge.consumption, Decimal("5.42"))
        self.assertEqual(charge.amount, Decimal("276.04"))  # 276.0406 → 276.04

    def test_first_reading_has_no_consumption(self):
        charge = BillingCalculator().charge(None, Decimal("100"), Tariff(Decimal("50")))
        self.assertEqual((charge.consumption, charge.amount), (Decimal("0"), Decimal("0.00")))


class RulesTest(unittest.TestCase):
    def test_less_than_previous_is_rejected(self):
        result = default_validator().validate(Decimal("129"), HISTORY)
        self.assertTrue(result.rejected)
        self.assertEqual(result.violations[0].code, "less_than_previous")

    def test_spike_is_accepted_but_flagged(self):
        result = default_validator().validate(Decimal("160"), HISTORY)  # расход 30 при среднем 5
        self.assertFalse(result.rejected)
        self.assertTrue(result.anomaly)

    def test_normal_value_passes(self):
        result = default_validator().validate(Decimal("135"), HISTORY)
        self.assertEqual(result.violations, ())

    def test_spike_needs_enough_history(self):
        short = ReadingHistory(previous=Decimal("130"), recent_consumptions=(Decimal("5"),))
        self.assertIsNone(ConsumptionSpike().check(Decimal("500"), short))

    def test_new_rule_plugs_in_without_changing_validator(self):
        """OCP: добавили правило — ReadingValidator не трогали."""
        class MaxEightDigits(ReadingRule):
            def check(self, value, history):
                if value >= Decimal("1e8"):
                    return Violation("too_long", Severity.REJECT, "Слишком много цифр")
                return None

        validator = ReadingValidator([NotLessThanPrevious(), MaxEightDigits()])
        self.assertTrue(validator.validate(Decimal("123456789"), HISTORY).rejected)


if __name__ == "__main__":
    unittest.main()
