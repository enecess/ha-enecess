"""Poll ecoPlug measurements and relay state with per-device availability."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import timedelta
import logging
from typing import TypeVar

from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from ..clients.cloud import EnecessApi, EnecessApiError, EnecessAuthError
from ..const import (
    CONF_CLOUD_UPDATE_INTERVAL,
    CONF_CLOUD_UPDATE_TIMEOUT,
    CONST_CLOUD_PASSWORD,
    CONST_CLOUD_TOKEN,
    CONST_CLOUD_USERNAME,
    CONST_ECOPLUG_DEVICES,
)
from .model import (
    EcoPlugConfig,
    EcoPlugSnapshot,
    parse_latest_plug_data,
    parse_plug_is_on,
)

_LOGGER = logging.getLogger(__name__)

_ResultT = TypeVar("_ResultT")
_ORDINARY_REQUEST_ERRORS = (
    EnecessApiError,
    ClientError,
    asyncio.TimeoutError,
    OSError,
)


class EcoPlugCloudCoordinator(DataUpdateCoordinator[dict[str, EcoPlugSnapshot]]):
    """Coordinate cloud polling and control for one ecoPlug account."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: EnecessApi,
    ) -> None:
        """Initialize the coordinator and its entry-owned connection state."""
        super().__init__(
            hass,
            logger=_LOGGER,
            config_entry=entry,
            name="enecess ecoPlug Cloud Coordinator",
            update_interval=timedelta(seconds=CONF_CLOUD_UPDATE_INTERVAL),
            always_update=False,
        )
        self._entry = entry
        self._api = api
        self._token_lock = asyncio.Lock()
        self._failed_requests: set[tuple[str, str]] = set()
        self._token: str = entry.data[CONST_CLOUD_TOKEN]
        self._username: str = entry.data[CONST_CLOUD_USERNAME]
        self._password: str = entry.data[CONST_CLOUD_PASSWORD]
        self._plugs = tuple(
            EcoPlugConfig(**item) for item in entry.data[CONST_ECOPLUG_DEVICES]
        )
        self._hardware_numbers = frozenset(plug.hardware_number for plug in self._plugs)
        self._control_versions = dict.fromkeys(self._hardware_numbers, 0)
        self._control_locks = {
            serial: asyncio.Lock() for serial in self._hardware_numbers
        }
        self._request_tasks: set[asyncio.Task[object]] = set()

    async def async_shutdown(self) -> None:
        """Stop scheduling and finish entry-owned polls and queued commands."""
        await super().async_shutdown()
        current = asyncio.current_task()
        requests = [task for task in self._request_tasks if task is not current]
        for task in requests:
            task.cancel()
        if requests:
            await asyncio.gather(*requests, return_exceptions=True)

    async def _refresh_token(self, failed_token: str) -> None:
        """Refresh once when concurrent requests rejected the same token."""
        async with self._token_lock:
            if self._shutdown_requested:
                raise asyncio.CancelledError
            if self._token != failed_token:
                return

            _LOGGER.warning("ecoPlug account token rejected; refreshing credentials")
            token = await self._api.generate_token(self._username, self._password)
            if self._shutdown_requested:
                raise asyncio.CancelledError
            if not token:
                raise EnecessAuthError("Cloud auth succeeded but token missing")

            self._token = token
            if self._entry.data.get(CONST_CLOUD_TOKEN) != token:
                self.hass.config_entries.async_update_entry(
                    self._entry,
                    data={**self._entry.data, CONST_CLOUD_TOKEN: token},
                )

    async def _request_with_auth_retry(
        self,
        request: Callable[[str], Awaitable[_ResultT]],
    ) -> _ResultT:
        """Run an authenticated request, refreshing and retrying at most once."""
        if self._shutdown_requested:
            raise asyncio.CancelledError
        failed_token = self._token
        try:
            result = await request(failed_token)
        except EnecessAuthError:
            await self._refresh_token(failed_token)
            result = await request(self._token)
        if self._shutdown_requested:
            raise asyncio.CancelledError
        return result

    async def _fetch_data(self, plug: EcoPlugConfig, token: str) -> dict[str, object]:
        return await self._api.get_plug_data(token, plug.hardware_number)

    async def _fetch_state(self, plug: EcoPlugConfig, token: str) -> dict[str, object]:
        return await self._api.get_plug_state(token, plug.hardware_number)

    def _request_error(
        self,
        plug: EcoPlugConfig,
        operation: str,
        result: object,
    ) -> str | None:
        key = (plug.hardware_number, operation)
        if not isinstance(result, BaseException):
            if key in self._failed_requests:
                self._failed_requests.remove(key)
                _LOGGER.info("ecoPlug %s %s request recovered", *key)
            return None
        if isinstance(result, EnecessAuthError):
            raise result
        if not isinstance(result, _ORDINARY_REQUEST_ERRORS):
            raise result

        message = "Cloud request failed"
        if key not in self._failed_requests:
            self._failed_requests.add(key)
            _LOGGER.error("ecoPlug %s %s request failed", *key)
        return message

    async def _fetch_one(
        self, plug: EcoPlugConfig, token: str
    ) -> tuple[object, object]:
        return await asyncio.gather(
            self._fetch_data(plug, token),
            self._fetch_state(plug, token),
            return_exceptions=True,
        )

    def _build_snapshot(
        self,
        plug: EcoPlugConfig,
        data_result: object,
        state_result: object,
    ) -> EcoPlugSnapshot:
        data_error = self._request_error(plug, "data", data_result)
        state_error = self._request_error(plug, "state", state_result)

        power_rt: float | None = None
        energy_total: float | None = None
        if data_error is None:
            power_rt, energy_total = parse_latest_plug_data(data_result)

        is_on: bool | None = None
        if state_error is None:
            is_on = parse_plug_is_on(state_result)

        return EcoPlugSnapshot(
            power_rt=power_rt,
            energy_total=energy_total,
            is_on=is_on,
            data_error=data_error,
            state_error=state_error,
        )

    async def _fetch_attempt(self, token: str) -> dict[str, EcoPlugSnapshot]:
        results = await asyncio.gather(
            *(self._fetch_one(plug, token) for plug in self._plugs)
        )

        # Auth invalidates the whole attempt, so detect it before converting
        # any ordinary request failures or publishing any snapshot values.
        for data_result, state_result in results:
            for result in (data_result, state_result):
                if isinstance(result, EnecessAuthError):
                    raise result

        return {
            plug.hardware_number: self._build_snapshot(plug, data_result, state_result)
            for plug, (data_result, state_result) in zip(
                self._plugs, results, strict=True
            )
        }

    async def _async_update_data(self) -> dict[str, EcoPlugSnapshot]:
        if self._shutdown_requested:
            raise asyncio.CancelledError
        task = asyncio.current_task()
        assert task is not None
        self._request_tasks.add(task)
        control_versions = self._control_versions.copy()
        poll_succeeded = False
        poll_cancelled = False
        try:
            async with asyncio.timeout(CONF_CLOUD_UPDATE_TIMEOUT):
                snapshots = await self._request_with_auth_retry(self._fetch_attempt)
                # Preserve commands accepted while this poll was in flight, but
                # still publish fresh readings and other devices' relay states.
                current = self.data or {}
                for serial, snapshot in snapshots.items():
                    if self._control_versions[serial] != control_versions[serial]:
                        commanded = current[serial]
                        snapshots[serial] = replace(
                            snapshot,
                            is_on=commanded.is_on,
                            state_error=commanded.state_error,
                            state_confirmed=commanded.state_confirmed,
                        )
                poll_succeeded = True
                return snapshots
        except EnecessAuthError as err:
            raise ConfigEntryAuthFailed("Cloud authentication failed") from err
        except _ORDINARY_REQUEST_ERRORS as err:
            raise UpdateFailed("Cloud request failed") from err
        except asyncio.CancelledError:
            poll_cancelled = True
            raise
        finally:
            self._request_tasks.discard(task)
            if not poll_succeeded:
                changed = self._invalidate_prior_confirmations(control_versions)
                if poll_cancelled:
                    # Real task cancellation skips HA's availability callbacks.
                    changed = changed or self.last_update_success
                    self.last_update_success = False
                if (
                    changed
                    and not self.last_update_success
                    and not self._shutdown_requested
                    and not self.hass.is_stopping
                ):
                    self.async_update_listeners()

    def _invalidate_prior_confirmations(self, control_versions: dict[str, int]) -> bool:
        """Expire relay acknowledgments superseded by a failed poll attempt."""
        current = self.data or {}
        updated = dict(current)
        changed = False
        for serial, snapshot in current.items():
            if (
                snapshot.state_confirmed
                and self._control_versions[serial] == control_versions[serial]
            ):
                updated[serial] = replace(snapshot, state_confirmed=False)
                changed = True
        if changed:
            self.data = updated
        return changed

    async def async_control(self, hardware_number: str, is_on: bool) -> None:
        """Set one selected plug and publish the accepted state immediately."""
        if self._shutdown_requested:
            raise asyncio.CancelledError
        if hardware_number not in self._hardware_numbers:
            raise ValueError(f"ecoPlug is not selected: {hardware_number}")

        task = asyncio.current_task()
        assert task is not None
        self._request_tasks.add(task)
        try:
            # Track commands while queued as well as while awaiting their ACK.
            async with self._control_locks[hardware_number]:
                await self._request_with_auth_retry(
                    lambda token: self._api.control_plug(token, hardware_number, is_on)
                )

                self._control_versions[hardware_number] += 1
                current = self.data or {}
                snapshot = current.get(hardware_number, EcoPlugSnapshot())
                updated = dict(current)
                updated[hardware_number] = replace(
                    snapshot,
                    is_on=is_on,
                    state_error=None,
                    state_confirmed=True,
                )
                changed = updated != current or (
                    not self.last_update_success and not snapshot.state_confirmed
                )
                self.data = updated
                if changed:
                    self.async_update_listeners()
        finally:
            self._request_tasks.discard(task)
