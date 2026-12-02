"""Recover the first calendar-month baseline from optional HA history."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .models import MeterReading, previous_month

_LOGGER = logging.getLogger(__name__)


def latest_reading(
    attributes: Iterable[Mapping[str, Any]], month: str
) -> MeterReading | None:
    """Select by supplier date, breaking ties by observation order."""
    result = None
    for item in attributes:
        reading = MeterReading.from_attributes(item)
        if reading is not None and reading.month == month and (
            result is None or reading.recorded_on >= result.recorded_on
        ):
            result = reading
    return result


async def async_recover_baseline(
    hass: HomeAssistant, entry_id: str, month: str
) -> MeterReading | None:
    """Read prior-month samples from the entry's existing balance sensor."""
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{DOMAIN}_{entry_id}_balance"
    )
    if entity_id is None or "recorder" not in hass.config.components:
        return None

    from homeassistant.components.recorder import get_instance
    from homeassistant.components.recorder.history import get_significant_states

    prior = previous_month(month)
    local_tz = dt_util.now().tzinfo
    start = datetime.fromisoformat(f"{prior}-01").replace(tzinfo=local_tz)
    end = datetime.fromisoformat(f"{month}-01").replace(tzinfo=local_tz)

    def lookup() -> MeterReading | None:
        rows = get_significant_states(
            hass,
            dt_util.as_utc(start),
            dt_util.as_utc(end),
            [entity_id],
            include_start_time_state=False,
            significant_changes_only=False,
        ).get(entity_id, [])
        return latest_reading((row.attributes for row in rows), prior)

    try:
        return await get_instance(hass).async_add_executor_job(lookup)
    except Exception as err:  # Optional history cannot break live balance and bills.
        _LOGGER.debug("Could not restore the monthly meter baseline: %s", type(err).__name__)
        return None
