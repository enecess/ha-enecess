"""Own one local ecoMain entry's solar calibration and daily refresh."""

import asyncio
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from functools import partial
from math import isfinite
from typing import Literal

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_time_change,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from ...const import DOMAIN
from ...runtime import EnecessConfigEntry
from .calibration import Calibration, fit_power, power_values
from .history import async_read_samples, history_window, recorder_retention
from .model import CalibrationOptions

_MAX_AGE = timedelta(days=7)
_MIN_BASELINE_RATIO = 0.9

type _Reason = Literal[
    "insufficient_history", "downward_shift", "history_unavailable", "expired"
]


def calibration_store(
    hass: HomeAssistant, entry: EnecessConfigEntry
) -> Store[dict[str, object]]:
    """Address the same store on removal even when Auto is no longer selected."""
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.solar_calibration")


class SolarCalibrationRuntime:
    """Manage a trusted reference separately from the currently usable line."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: EnecessConfigEntry,
        options: CalibrationOptions,
    ) -> None:
        """Bind to the entry without reading history before platform registration."""
        self._hass = hass
        self._entry = entry
        self._options = options
        self._store = calibration_store(hass, entry)
        self._reference: Calibration | None = None
        self._cancel_daily: Callable[[], None] | None = None
        self._cancel_expiry: Callable[[], None] | None = None
        self._task: asyncio.Task[None] | None = None
        self.line: Calibration | None = None
        self.status: Literal["learning", "ready", "frozen", "unavailable"] = "learning"
        self.reason: _Reason | None = "insufficient_history"
        self.valid_days = 0
        self.effective_days: int | None = None
        self.updated_at: datetime | None = None

    async def async_start(self) -> None:
        """Restore the last compatible fit and schedule work after registration."""
        stored = await self._store.async_load()
        if stored is not None and not self._restore(stored):
            await self.async_remove()
        self._cancel_daily = async_track_time_change(
            self._hass, self._schedule, hour=0, minute=10, second=0
        )
        self._schedule()

    def _restore(self, stored: object) -> bool:
        """Validate persisted coefficients and their applicable history scope once."""
        if not isinstance(stored, dict):
            return False
        slope, offset = stored.get("slope"), stored.get("offset_w")
        days, valid = stored.get("effective_days"), stored.get("valid_days")
        stamp = stored.get("updated_at")
        since = self._options.since
        policy = recorder_retention(self._hass)
        period = self._options.period or (policy.default_period if policy else None)
        saved_period = stored.get("period")
        if (
            not all(
                type(number) in (int, float) and isfinite(number)
                for number in (slope, offset)
            )
            or slope <= 0
            or type(days) is not int
            or type(valid) is not int
            or not 0 < valid <= days
            or stored.get("since") != (since.isoformat() if since else None)
            or not isinstance(stamp, str)
        ):
            return False
        if period is None:
            # Without Recorder, only a possible first-use default can match.
            if not (
                (saved_period == "system" and days <= 14)
                or (saved_period == "14" and days == 14)
            ):
                return False
        elif saved_period != period or (
            policy is not None and days != policy.effective_days(period)
        ):
            return False
        updated = None
        with suppress(ValueError):
            updated = datetime.fromisoformat(stamp)
        if (
            updated is None
            or updated.utcoffset() != timedelta(0)
            or updated > dt_util.utcnow()
            or (since is not None and updated < since)
        ):
            return False
        self.effective_days = days
        self._accept(Calibration(slope, offset), updated.astimezone(UTC), valid)
        return True

    @callback
    def _schedule(self, _now: datetime | None = None) -> None:
        """Keep at most one background read per entry."""
        if self._cancel_daily is not None and (self._task is None or self._task.done()):
            self._task = self._entry.async_create_background_task(
                self._hass, self._async_fit(), "enecess solar calibration"
            )

    async def async_refresh(self) -> None:
        """Request a refresh and wait for the entry's current job."""
        self._schedule()
        if self._task is not None:
            await self._task

    async def async_reconfigure(
        self, options: CalibrationOptions, *, refresh: bool = True
    ) -> None:
        """Invalidate a changed scope and leave any reload to start its own fit."""
        if options == self._options:
            return
        await self._async_cancel_refresh()
        self._options = options
        await self.async_remove()
        if refresh:
            await self.async_refresh()

    def _publish(self, line: Calibration | None) -> None:
        """Refresh listeners without touching coordinator data or polling."""
        if self.line != line:
            self.line = line
            coordinator = self._entry.runtime_data.coordinator
            coordinator.async_update_listeners()

    def _accept(self, line: Calibration, updated: datetime, valid_days: int) -> None:
        """Keep an expired reference for detecting continued limiting only."""
        self._reference = line
        self.updated_at = updated
        self.valid_days = valid_days
        if self._cancel_expiry is not None:
            self._cancel_expiry()
        expires = updated + _MAX_AGE
        if expires <= dt_util.utcnow():
            self._expire(expires)
            return
        self._cancel_expiry = async_track_point_in_utc_time(
            self._hass, self._expire, expires
        )
        self.status, self.reason = "ready", None
        self._publish(line)

    @callback
    def _expire(self, _now: datetime) -> None:
        """Stop publishing an old fit even between daily refreshes."""
        self._cancel_expiry = None
        self.status, self.reason = "learning", "expired"
        self._publish(None)

    def _hold(self, reason: _Reason) -> None:
        """Keep an unexpired fit without advancing its acceptance time."""
        self.reason = reason
        if self.line is not None:
            self.status = "frozen"
        elif reason == "history_unavailable":
            self.status = "unavailable"
        else:
            self.status = "learning"

    async def _async_fit(self) -> None:
        """Recheck retention and fit completed history away from the event loop."""
        now = dt_util.now()
        if (
            self._cancel_expiry is not None
            and self.updated_at is not None
            and now >= self.updated_at + _MAX_AGE
        ):
            self._cancel_expiry()
            self._expire(now)
        policy = recorder_retention(self._hass)
        if policy is None:
            self._hold("history_unavailable")
            return
        period = self._options.period or policy.default_period
        days = policy.effective_days(period)
        if self._reference is not None and self.effective_days != days:
            await self.async_remove()
        self.effective_days = days
        since = self._options.since
        bounds = history_window(now, days, since)
        if bounds is None:
            self._hold("insufficient_history")
            return
        samples = await async_read_samples(self._hass, self._entry, *bounds)
        if samples is None:
            self._hold("history_unavailable")
            return
        fit = await self._hass.async_add_executor_job(
            partial(fit_power, samples, days=days, zone=now.tzinfo)
        )
        self.valid_days = fit.valid_days
        candidate = fit.line
        if candidate is None:
            self._hold("insufficient_history")
            return
        reference = self._reference
        if reference is not None and any(
            power_values(w, 0, candidate)[0]
            < _MIN_BASELINE_RATIO * power_values(w, 0, reference)[0]
            for w in (fit.reference_w / 2, fit.reference_w)
        ):
            self._hold("downward_shift")
            return

        updated = dt_util.utcnow()
        self._accept(candidate, updated, fit.valid_days)
        await self._store.async_save(
            {
                "slope": candidate.slope,
                "offset_w": candidate.offset_w,
                "valid_days": fit.valid_days,
                "updated_at": updated.isoformat(),
                "period": period,
                "effective_days": days,
                "since": since.isoformat() if since else None,
            }
        )

    async def async_shutdown(self) -> None:
        """Detach timers and finish cancelling the entry's pending work."""
        if self._cancel_daily is not None:
            self._cancel_daily()
            self._cancel_daily = None
        if self._cancel_expiry is not None:
            self._cancel_expiry()
            self._cancel_expiry = None
        await self._async_cancel_refresh()

    async def _async_cancel_refresh(self) -> None:
        """Stop the current fit before changing or disposing of its scope."""
        if self._task is not None and not self._task.done():
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
        self._task = None

    async def async_remove(self) -> None:
        """Forget a previous learning scope without deleting Recorder history."""
        if self._cancel_expiry is not None:
            self._cancel_expiry()
            self._cancel_expiry = None
        self._reference = None
        self.updated_at = None
        self.valid_days = 0
        self.effective_days = None
        self.status, self.reason = "learning", "insufficient_history"
        self._publish(None)
        await self._store.async_remove()
