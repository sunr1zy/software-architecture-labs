import unittest
from decimal import Decimal

from arendabot.application.dto import (
    NeedsManualInput,
    PhotoRecognized,
    ReadingSource,
    RecognitionResult,
    RecognizePhotoCommand,
    SubmitReadingCommand,
)
from arendabot.application.errors import MeterNotFound, ReadingRejected
from arendabot.infrastructure.memory import FakeRecognizer
from tests.fixtures import (
    BLURRY_PHOTO,
    COLD_WATER,
    CONTRACT,
    ELECTRICITY,
    GOOD_PHOTO,
    PERIOD,
    STRANGER,
    TENANT,
    make_world,
)


def submit(meter_id, value, tenant=TENANT, source=ReadingSource.MANUAL):
    return SubmitReadingCommand(tenant_id=tenant, meter_id=meter_id, value=Decimal(value), source=source)


class RecognizePhotoTest(unittest.IsolatedAsyncioTestCase):
    async def test_confident_photo_is_proposed_and_stored(self):
        w = make_world()
        result = await w.service.recognize_photo(RecognizePhotoCommand(TENANT, COLD_WATER, GOOD_PHOTO))
        self.assertIsInstance(result, PhotoRecognized)
        self.assertEqual(result.value, Decimal("135.42"))
        self.assertIn(result.photo_key, w.files.objects)

    async def test_low_confidence_asks_manual_input(self):
        w = make_world()
        result = await w.service.recognize_photo(RecognizePhotoCommand(TENANT, COLD_WATER, BLURRY_PHOTO))
        self.assertIsInstance(result, NeedsManualInput)

    async def test_any_recognizer_with_same_contract_fits(self):
        """LSP: распознаватель, который «ничего не умеет», не ломает сервис."""
        w = make_world()
        w.service._recognizer = FakeRecognizer({})  # всегда RecognitionResult.failed()
        result = await w.service.recognize_photo(RecognizePhotoCommand(TENANT, COLD_WATER, GOOD_PHOTO))
        self.assertIsInstance(result, NeedsManualInput)
        self.assertEqual(RecognitionResult.failed().confidence, result.confidence)


class SubmitReadingTest(unittest.IsolatedAsyncioTestCase):
    async def test_happy_path_saves_charges_and_notifies(self):
        w = make_world()
        result = await w.service.submit_reading(submit(COLD_WATER, "135.42", source=ReadingSource.PHOTO))
        self.assertEqual((result.consumption, result.amount), (Decimal("5.42"), Decimal("276.04")))
        self.assertFalse(result.obligation_completed)  # электричество ещё не передано
        self.assertEqual(w.db.committed, 1)
        self.assertEqual(len(w.events.events), 1)

    async def test_obligation_closed_when_last_meter_submitted(self):
        w = make_world()
        await w.service.submit_reading(submit(COLD_WATER, "135"))
        result = await w.service.submit_reading(submit(ELECTRICITY, "12460"))
        self.assertTrue(result.obligation_completed)
        self.assertEqual(w.db.obligations[(CONTRACT, PERIOD)], "done")

    async def test_value_below_previous_is_rejected_and_nothing_saved(self):
        w = make_world()
        before = len(w.db.readings)
        with self.assertRaises(ReadingRejected):
            await w.service.submit_reading(submit(COLD_WATER, "99"))
        self.assertEqual(len(w.db.readings), before)
        self.assertEqual(w.events.events, [])

    async def test_spike_is_saved_with_anomaly_flag(self):
        w = make_world()
        result = await w.service.submit_reading(submit(ELECTRICITY, "13300"))  # 1000 кВт·ч при 150
        self.assertTrue(result.is_anomaly)
        self.assertTrue(w.events.events[0].is_anomaly)

    async def test_stranger_cannot_submit(self):
        w = make_world()
        with self.assertRaises(MeterNotFound):
            await w.service.submit_reading(submit(COLD_WATER, "135", tenant=STRANGER))

    async def test_resubmission_in_same_period_replaces_value(self):
        w = make_world()
        await w.service.submit_reading(submit(COLD_WATER, "135"))
        await w.service.submit_reading(submit(COLD_WATER, "136"))
        this_month = [r for r in w.db.readings if r.meter_id == COLD_WATER and r.period == PERIOD]
        self.assertEqual([r.value for r in this_month], [Decimal("136")])


if __name__ == "__main__":
    unittest.main()
