"""Own one local ecoMain entry's solar calibration and daily refresh."""

import asyncio
from collections.abc import Callable
from contextlib import suppress
from datetime import datetime, timedelta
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
from .calibration import Calibration, baseline_dropped
from .history import async_fit_history, recorder_retention
from .model import (
    CalibrationOptions,
    CalibrationResult,
    result_from_fit,
    result_from_storage,
)

_MAX_AGE = timedelta(days=7)

type _Status = Literal["learning", "ready", "frozen", "unavailable", "pending"]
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
        self.active_result: CalibrationResult | None = None
        self.line: Calibration | None = None
        self.status: _Status = "learning"
        self.reason: _Reason | None = "insufficient_history"
        self._attempt_valid_days: int | None = None
        self.effective_days: int | None = None
        self.updated_at: datetime | None = None

    @property
    def valid_days(self) -> int | None:
        """Show accepted coverage until expiry, then the latest attempted coverage."""
        if self.active_result is not None:
            return self.active_result.valid_days
        return self._attempt_valid_days

    async def async_start(self) -> None:
        """Publish a fixed result or resume Auto after platform registration."""
        if self._options.mode == "manual":
            self._publish_manual()
            return
        stored = await self._store.async_load()
        if stored is not None and not self._restore(stored):
            await self.async_remove()
        self._cancel_daily = async_track_time_change(
            self._hass, self._schedule, hour=0, minute=10, second=0
        )
        self._schedule()

    def _publish_manual(self) -> None:
        """Keep the saved result independent of the limits for the next fit."""
        result = self._options.manual_result
        changed = result != self.active_result
        self.active_result = result
        self.updated_at = result.updated_at if result else None
        self.effective_days = result.effective_days if result else None
        self.status = "ready" if result else "pending"
        self.reason = None
        self._publish(result.line if result else None, result_changed=changed)

    def _restore(self, stored: object) -> bool:
        """Restore a valid result only within the current Auto history scope."""
        result = result_from_storage(stored, now=dt_util.utcnow())
        if result is None or result.since != self._options.since:
            return False
        policy = recorder_retention(self._hass)
        period = self._options.period or (policy.default_period if policy else None)
        days = result.effective_days
        if period is None:
            # Without Recorder, only a possible first-use default can match.
            if not (
                (result.period == "system" and days <= 14)
                or (result.period == "14" and days == 14)
            ):
                return False
        elif result.period != period or (
            policy is not None and days != policy.effective_days(period)
        ):
            return False
        self._accept(result)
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
        """Apply a manual replacement and invalidate Auto only for changed limits."""
        if options == self._options:
            return
        scope_changed = options.scope != self._options.scope
        if self._options.mode == "manual":
            if options.mode == "manual":
                self._options = options
                self._publish_manual()
            if scope_changed:
                await self._store.async_remove()
            return
        if not scope_changed:
            return
        await self._async_cancel_refresh()
        self._options = options
        await self.async_remove()
        if refresh and options.mode == "auto":
            await self.async_refresh()

    def _publish(
        self, line: Calibration | None, *, result_changed: bool = False
    ) -> None:
        """Refresh listeners without touching coordinator data or polling."""
        if result_changed or self.line != line:
            self.line = line
            coordinator = self._entry.runtime_data.coordinator
            coordinator.async_update_listeners()

    def _accept(self, result: CalibrationResult) -> None:
        """Keep an expired reference for detecting continued limiting only."""
        self._reference = result.line
        self.updated_at = result.updated_at
        self._attempt_valid_days = None
        self.effective_days = result.effective_days
        if self._cancel_expiry is not None:
            self._cancel_expiry()
        expires = result.updated_at + _MAX_AGE
        if expires <= dt_util.utcnow():
            self._expire(expires)
            return
        self._cancel_expiry = async_track_point_in_utc_time(
            self._hass, self._expire, expires
        )
        self.status, self.reason = "ready", None
        self.active_result = result
        self._publish(result.line)

    @callback
    def _expire(self, _now: datetime) -> None:
        """Stop publishing an old fit even between daily refreshes."""
        self._cancel_expiry = None
        self.status, self.reason = "learning", "expired"
        self.active_result = None
        self._publish(None)

    def _hold(self, reason: _Reason, valid_days: int | None = None) -> None:
        """Keep an unexpired fit without advancing its acceptance time."""
        self.reason = reason
        self._attempt_valid_days = valid_days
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
        fit = await async_fit_history(
            self._hass, self._entry, now=now, days=days, since=since
        )
        if fit is None:
            self._hold("history_unavailable")
            return
        result = result_from_fit(
            fit, period=period, days=days, since=since, updated_at=dt_util.utcnow()
        )
        if result is None:
            self._hold("insufficient_history", fit.valid_days)
            return
        if self._reference is not None and baseline_dropped(
            result.line, self._reference, result.reference_w
        ):
            self._hold("downward_shift", fit.valid_days)
            return

        self._accept(result)
        await self._store.async_save(result.as_dict())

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
        self.active_result = None
        self.updated_at = None
        self._attempt_valid_days = None
        self.effective_days = None
        self.status, self.reason = "learning", "insufficient_history"
        self._publish(None)
        await self._store.async_remove()
