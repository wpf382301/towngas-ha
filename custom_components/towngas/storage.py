"""Persistent sanitized bill history for Towngas."""
from __future__ import annotations

from collections.abc import Iterable
from copy import deepcopy
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import STORAGE_KEY_PREFIX, STORAGE_VERSION
from .models import MeterReading


class TowngasStorage:
    """Merge bills by month without deleting older records."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{STORAGE_KEY_PREFIX}.{entry_id}"
        )
        self._bills: dict[str, dict[str, Any]] = {}
        self._readings: dict[str, MeterReading] = {}

    async def async_load(self) -> None:
        """Load a previously saved history."""
        stored = await self._store.async_load()
        if not isinstance(stored, dict):
            return
        bills = stored.get("bills")
        if isinstance(bills, dict):
            self._bills = {
                month: deepcopy(bill)
                for month, bill in bills.items()
                if isinstance(month, str) and isinstance(bill, dict)
            }
        readings = stored.get("meter_readings")
        if isinstance(readings, dict):
            for month, attributes in readings.items():
                if isinstance(attributes, dict):
                    reading = MeterReading.from_attributes(attributes)
                    if reading is not None and reading.month == month:
                        self._readings[month] = reading

    @property
    def bills(self) -> list[dict[str, Any]]:
        """Return all bills ordered newest first."""
        return [
            deepcopy(self._bills[month])
            for month in sorted(self._bills, reverse=True)
        ]

    def meter_reading(self, month: str) -> MeterReading | None:
        """Return the latest supplier-dated reading retained for a month."""
        return self._readings.get(month)

    async def async_merge(
        self,
        bills: list[dict[str, Any]],
        *,
        readings: Iterable[MeterReading] = (),
    ) -> list[dict[str, Any]]:
        """Merge bills and persist the latest reading in each of two months."""
        merged = deepcopy(self._bills)
        for bill in bills:
            month = bill.get("month")
            if isinstance(month, str) and month:
                merged[month] = {**merged.get(month, {}), **deepcopy(bill)}
        merged_readings = dict(self._readings)
        for reading in readings:
            old = merged_readings.get(reading.month)
            if old is None or reading.recorded_on >= old.recorded_on:
                merged_readings[reading.month] = reading
        merged_readings = dict(sorted(merged_readings.items())[-2:])
        if merged != self._bills or merged_readings != self._readings:
            await self._store.async_save({
                "bills": merged,
                "meter_readings": {
                    month: {
                        "meter_reading": reading.value,
                        "meter_reading_date": reading.recorded_on.isoformat(),
                    }
                    for month, reading in merged_readings.items()
                },
            })
            self._bills = merged
            self._readings = merged_readings
        return self.bills
