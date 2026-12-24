"""Read paired five-minute ecoSolarMonitor statistics within Recorder retention."""

from __future__ import annotations

from asyncio import shield
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from math import isfinite
from typing import TYPE_CHECKING

from homeassistant.helpers import entity_registry

from ...const import CONST_ADD_MODE_LOCAL, DOMAIN
from ..const import CONF_ECOMAIN_SOLAR_DEVICE_INDEX, CONST_ECOMAIN_SERIAL
from ..identity import sensor_unique_id
from .calibration import Calibration, Fit, Sample, fit_power
from .model import CalibrationPeriod

if TYPE_CHECKING:
    from homeassistant.components.recorder import Recorder
    from homeassistant.components.recorder.statistics import StatisticsRow
    from homeassistant.core import HomeAssistant

    from ...runtime import EnecessConfigEntry

_INTERVAL = timedelta(minutes=5)
_BATCH = timedelta(days=14)


@dataclass(frozen=True)
class Retention:
    """Recorder's current configured limit, even when automatic purging is off."""

    days: int
    auto_purge: bool

    @property
    def default_period(self) -> CalibrationPeriod:
        """Suggest the shorter of 14 days and the current system limit."""
        return "system" if self.days <= 14 else "14"

    def effective_days(self, saved: CalibrationPeriod | None) -> int:
        """Cap a fixed preference for this read without changing the stored choice."""
        period = saved or self.default_period
        return self.days if period == "system" else min(int(period), self.days)


def _loaded_recorder(hass: HomeAssistant) -> Recorder | None:
    if "recorder" not in hass.config.components:
        return None

    from homeassistant.helpers.recorder import DATA_INSTANCE  # noqa: PLC0415

    recorder = hass.data.get(DATA_INSTANCE)
    return recorder if recorder and recorder.enabled else None


def recorder_retention(hass: HomeAssistant) -> Retention | None:
    """Read the live Recorder policy without assuming that Recorder is enabled."""
    recorder = _loaded_recorder(hass)
    if recorder is None:
        return None
    return Retention(recorder.keep_days, recorder.auto_purge)


def period_choices(limit: int) -> tuple[tuple[str, int], ...]:
    """Offer shorter fixed windows followed by the distinct system limit."""
    return (
        *((str(days), days) for days in (3, 7, 14) if days < limit),
        ("system", limit),
    )


def history_window(
    now: datetime, days: int, since: datetime | None
) -> tuple[datetime, datetime] | None:
    """Return UTC bounds for whole intervals ending before today's local data."""
    start = (now - timedelta(days=days)).astimezone(UTC)
    if since is not None:
        start = max(start, since.astimezone(UTC))
    end = now.replace(hour=0, minute=0, second=0, microsecond=0, fold=0).astimezone(UTC)
    aligned = start.replace(minute=start.minute // 5 * 5, second=0, microsecond=0)
    if start != aligned:
        start = aligned + _INTERVAL
    return (start, end) if start + _INTERVAL <= end else None


def _power_intervals(
    rows: Iterable[StatisticsRow], start: float, end: float
) -> dict[float, tuple[float, float]]:
    """Index complete, finite means and spans by Recorder's UTC epoch seconds."""
    intervals = {}
    seconds = _INTERVAL.total_seconds()
    for row in rows:
        stamp = row["start"]
        if not (
            start <= stamp < end
            and stamp % seconds == 0
            and row.get("end") == stamp + seconds <= end
        ):
            continue
        mean, low, high = row.get("mean"), row.get("min"), row.get("max")
        if mean is None or low is None or high is None:
            continue
        span = high - low
        if span >= 0 and isfinite(mean) and isfinite(span):
            intervals[stamp] = (mean, span)
    return intervals


def _read_batch(
    hass: HomeAssistant, start: datetime, end: datetime, estimate: str, actual: str
) -> list[Sample]:
    """Query and pair one bounded batch entirely in Recorder's executor."""
    from homeassistant.components.recorder.statistics import (  # noqa: PLC0415
        statistics_during_period,
    )

    rows = statistics_during_period(
        hass,
        start,
        end,
        {estimate, actual},
        "5minute",
        {"power": "W"},
        {"mean", "min", "max"},
    )
    first, stop = start.timestamp(), end.timestamp()
    estimates = _power_intervals(rows.get(estimate, ()), first, stop)
    actuals = _power_intervals(rows.get(actual, ()), first, stop)
    return [
        Sample(
            datetime.fromtimestamp(stamp, UTC),
            estimates[stamp][0],
            actuals[stamp][0],
            estimates[stamp][1],
            actuals[stamp][1],
        )
        for stamp in sorted(estimates.keys() & actuals.keys())
    ]


async def async_read_samples(
    hass: HomeAssistant, entry: EnecessConfigEntry, start: datetime, end: datetime
) -> list[Sample] | None:
    """Return paired data, an empty window, or None for unavailable history."""
    if end - start < _INTERVAL:
        return []
    recorder = _loaded_recorder(hass)
    if recorder is None:
        return None
    registry = entity_registry.async_get(hass)

    def source(key: str) -> str | None:
        unique_id = sensor_unique_id(
            entry.data[CONST_ECOMAIN_SERIAL],
            CONF_ECOMAIN_SOLAR_DEVICE_INDEX,
            key,
            CONST_ADD_MODE_LOCAL,
        )
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
        if entity_id is None:
            return None
        entity = registry.async_get(entity_id)
        if (
            entity is None
            or entity.disabled
            or entity.config_entry_id != entry.entry_id
        ):
            return None
        if recorder.entity_filter is not None and not recorder.entity_filter(entity_id):
            return None
        return entity_id

    estimate = source("solar_estimated_power")
    actual = source("solar_actual_power")
    if not estimate or not actual or not await shield(recorder.async_db_ready):
        return None

    from sqlalchemy.exc import SQLAlchemyError  # noqa: PLC0415

    samples = []
    while start < end:
        stop = min(start + _BATCH, end)
        try:
            batch = await recorder.async_add_executor_job(
                _read_batch, hass, start, stop, estimate, actual
            )
        except (SQLAlchemyError, RuntimeError):
            return None
        samples.extend(batch)
        start = stop
    return samples


async def async_fit_history(
    hass: HomeAssistant,
    entry: EnecessConfigEntry,
    *,
    now: datetime,
    days: int,
    since: datetime | None,
    comparison: Calibration | None = None,
) -> Fit | None:
    """Fit completed history in the local time zone, returning None on read failure."""
    bounds = history_window(now, days, since)
    samples = await async_read_samples(hass, entry, *bounds) if bounds else []
    if samples is None:
        return None
    return await hass.async_add_executor_job(
        partial(fit_power, samples, days=days, zone=now.tzinfo, comparison=comparison)
    )
