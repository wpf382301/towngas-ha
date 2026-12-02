"""Tests for retained Towngas bill history."""
from __future__ import annotations

from datetime import date
import unittest
from unittest.mock import patch

from custom_components.towngas.models import MeterReading
from custom_components.towngas.storage import TowngasStorage


class FakeStore:
    initial: dict | None = None

    def __init__(self, *args: object) -> None:
        self.saved: dict | None = None

    async def async_load(self) -> dict | None:
        return self.initial

    async def async_save(self, data: dict) -> None:
        self.saved = data


class TowngasStorageTests(unittest.IsolatedAsyncioTestCase):
    """Ensure absent server records never delete saved bills."""

    @patch("custom_components.towngas.storage.Store", FakeStore)
    async def test_merge_updates_and_retains_history(self) -> None:
        FakeStore.initial = {
            "bills": {
                "2026-07": {"month": "2026-07", "usage": 16, "charge": 40},
                "2025-12": {"month": "2025-12", "usage": 10, "charge": 29.7},
            }
        }
        storage = TowngasStorage(object(), "entry")
        await storage.async_load()

        bills = await storage.async_merge(
            [{"month": "2026-07", "usage": 16, "charge": 47.52}]
        )

        self.assertEqual([item["month"] for item in bills], ["2026-07", "2025-12"])
        self.assertEqual(bills[0]["charge"], 47.52)

    @patch("custom_components.towngas.storage.Store", FakeStore)
    async def test_monthly_readings_survive_restart_and_ignore_backdated_samples(self) -> None:
        FakeStore.initial = {"bills": {"2026-11": {"month": "2026-11"}}}
        storage = TowngasStorage(object(), "entry")
        await storage.async_load()
        nov = MeterReading(date(2026, 11, 30), 146)
        dec = MeterReading(date(2026, 12, 2), 147)
        await storage.async_merge([], readings=[nov, dec])
        await storage.async_merge([], readings=[MeterReading(date(2026, 11, 25), 143)])

        FakeStore.initial = storage._store.saved
        restored = TowngasStorage(object(), "entry")
        await restored.async_load()
        self.assertEqual(restored.meter_reading("2026-11"), nov)
        self.assertEqual(restored.meter_reading("2026-12"), dec)
        await restored.async_merge([], readings=[MeterReading(date(2027, 1, 2), 148)])
        self.assertIsNone(restored.meter_reading("2026-11"))
        self.assertEqual(restored.meter_reading("2026-12"), dec)
        self.assertEqual(restored.bills, [{"month": "2026-11"}])


if __name__ == "__main__":
    unittest.main()
