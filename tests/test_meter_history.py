"""Tests for optional Recorder bootstrap of a month-end meter sample."""
from datetime import date, datetime
from types import SimpleNamespace
import unittest
from zoneinfo import ZoneInfo
from unittest.mock import Mock, patch

from custom_components.towngas.meter_history import async_recover_baseline
from custom_components.towngas.models import MeterReading


class TowngasMeterHistoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_restore_latest_dated_sample_from_prior_local_month(self) -> None:
        entity_id = "sensor.gas_balance"
        hass = SimpleNamespace(config=SimpleNamespace(components={"recorder"}))
        registry = Mock()
        registry.async_get_entity_id.return_value = entity_id
        recorder = Mock()

        async def execute(lookup):
            return lookup()

        recorder.async_add_executor_job.side_effect = execute
        samples = [
            {"meter_reading_date": "2026-11-25", "meter_reading": 143},
            {"meter_reading_date": "2026-11-30", "meter_reading": 145},
            {"meter_reading_date": "2026-11-30", "meter_reading": 146},
            {"meter_reading_date": "2026-12-01", "meter_reading": 147},
            {"meter_reading_date": "2026-11-30", "meter_reading": "unavailable"},
            {"meter_reading_date": "2026-11-29", "meter_reading": 144},
        ]
        now = datetime(2026, 12, 2, tzinfo=ZoneInfo("Asia/Shanghai"))
        with (
            patch("custom_components.towngas.meter_history.er.async_get", return_value=registry),
            patch("custom_components.towngas.meter_history.dt_util.now", return_value=now),
            patch("homeassistant.components.recorder.get_instance", return_value=recorder),
            patch("homeassistant.components.recorder.history.get_significant_states") as history,
        ):
            history.return_value = {
                entity_id: [SimpleNamespace(attributes=attrs) for attrs in samples]
            }
            self.assertEqual(
                await async_recover_baseline(hass, "abc", "2026-12"),
                MeterReading(date(2026, 11, 30), 146),
            )
        registry.async_get_entity_id.assert_called_once_with("sensor", "towngas", "towngas_abc_balance")
        _, start, end, entities = history.call_args.args
        self.assertEqual(start.isoformat(), "2026-10-31T16:00:00+00:00")
        self.assertEqual(end.isoformat(), "2026-11-30T16:00:00+00:00")
        self.assertEqual(entities, [entity_id])
        self.assertFalse(history.call_args.kwargs["significant_changes_only"])

    async def test_no_recorder_does_not_block_setup(self) -> None:
        hass = SimpleNamespace(config=SimpleNamespace(components=set()))
        with patch("custom_components.towngas.meter_history.er.async_get"):
            self.assertIsNone(await async_recover_baseline(hass, "abc", "2026-12"))
