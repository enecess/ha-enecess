"""Poll and normalize ecoMain measurements over Modbus or the cloud."""

import asyncio
from datetime import timedelta
import logging
import math

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from pymodbus import ModbusException

from ..clients.cloud import EnecessApi, EnecessApiError, EnecessAuthError
from ..clients.modbus import (
    EnecessModbusClient,
    decode_int16,
    decode_int32_word_swap,
    decode_int64_word_swap,
)
from ..const import (
    CONF_CLOUD_UPDATE_INTERVAL,
    CONF_CLOUD_UPDATE_TIMEOUT,
    CONF_ECOMAIN_PORT,
    CONF_LOCAL_UPDATE_INTERVAL,
    CONF_LOCAL_UPDATE_TIMEOUT,
    CONST_CLOUD_PASSWORD,
    CONST_CLOUD_TOKEN,
    CONST_CLOUD_USERNAME,
    CONST_LOCAL_UPDATE_INTERVAL,
    DOMAIN,
)
from .const import (
    CONF_ECOMAIN_FIRMWARE_VERSION_REGISTER,
    CONF_ECOMAIN_MIN_FIRMWARE_VERSION,
    CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_COUNT,
    CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_START,
    CONF_ECOMAIN_SOLAR_DEVICE_INDEX,
    CONF_ECOMAIN_SOLAR_FIRMWARE_VERSION,
    CONST_ECOMAIN_CLOUD_SLAVE_MAP,
    CONST_ECOMAIN_HOST,
    CONST_ECOMAIN_PORT,
    CONST_ECOMAIN_SERIAL,
)
from .energy import CloudEnergyStore
from .model import RegisterSpec
from .selection import available_local_measurements, build_entry_specs

_LOGGER = logging.getLogger(__name__)


_MAX_READ_REGISTERS = 125
# Half-open windows where a read can include unselected meter registers.
_METER_READ_WINDOWS = (
    (0, 352),
    (352, 704),
    (704, 880),
    (900, 988),
    (1000, 1088),
    (1100, 1188),
    (1200, 1329),
    (1400, 1401),
)


def build_read_blocks(specs: list[RegisterSpec]) -> list[tuple[int, int]]:
    """Minimize requests, then registers, while reading each complete value."""
    intervals = sorted(
        {
            (spec.address, spec.regs)
            for spec in specs
            if spec.address is not None and spec.regs is not None
        }
    )
    costs = [(0, 0)] * (len(intervals) + 1)
    next_indices = [0] * len(intervals)
    for index in range(len(intervals) - 1, -1, -1):
        start, width = intervals[index]
        if not 1 <= width <= _MAX_READ_REGISTERS:
            raise ValueError(f"Unsupported register count: {width}")
        window_end = next(
            (end for lower, end in _METER_READ_WINDOWS if lower <= start < end),
            None,
        )
        limit = start + _MAX_READ_REGISTERS
        if window_end is not None:
            limit = min(limit, window_end)

        end = start + width
        next_index = index + 1
        requests, registers = costs[next_index]
        best_cost = (requests + 1, registers + width)
        for last in range(index + 1, len(intervals)):
            address, width = intervals[last]
            # Outside the meter windows, including solar, values must be adjacent.
            if address + width > limit or (window_end is None and address != end):
                break
            end = address + width
            requests, registers = costs[last + 1]
            cost = (requests + 1, registers + end - start)
            # Candidates grow in order, so ties favor the longest first block.
            if cost <= best_cost:
                best_cost = cost
                next_index = last + 1
        costs[index] = best_cost
        next_indices[index] = next_index

    blocks = []
    index = 0
    while index < len(intervals):
        start, _ = intervals[index]
        index = next_indices[index]
        address, width = intervals[index - 1]
        blocks.append((start, address + width - start))
    return blocks


class EcoMainModbusCoordinator(DataUpdateCoordinator[dict[str, float]]):
    """Coordinator for ecoMain local Modbus polling."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: EnecessModbusClient,
        specs: list[RegisterSpec],
    ) -> None:
        """Initialize the coordinator and its entry-owned connection state."""
        super().__init__(
            hass,
            logger=_LOGGER,
            config_entry=entry,
            name="enecess ecoMain Local Coordinator",
            update_interval=timedelta(
                seconds=entry.options.get(
                    CONST_LOCAL_UPDATE_INTERVAL, CONF_LOCAL_UPDATE_INTERVAL
                )
            ),
            always_update=False,
        )
        self._entry = entry
        self._client = client
        self._requested_specs = list(specs)
        self.specs = list(specs)
        self.firmware_version: int | None = None
        self._validated_target: tuple[str, int] | None = None
        self._poll_tasks: set[asyncio.Task[object]] = set()

    async def async_shutdown(self) -> None:
        """Finish cancelled polls before the entry closes its Modbus connection."""
        await super().async_shutdown()
        current = asyncio.current_task()
        polls = [task for task in self._poll_tasks if task is not current]
        for task in polls:
            task.cancel()
        if polls:
            await asyncio.gather(*polls, return_exceptions=True)

    async def _async_update_data(self) -> dict[str, float]:
        if self._shutdown_requested:
            raise asyncio.CancelledError
        task = asyncio.current_task()
        assert task is not None
        self._poll_tasks.add(task)
        try:
            async with asyncio.timeout(CONF_LOCAL_UPDATE_TIMEOUT):
                return await self._async_read_data()
        except UpdateFailed:
            raise
        except (ModbusException, OSError, TimeoutError) as err:
            raise UpdateFailed(str(err)) from err
        finally:
            self._poll_tasks.discard(task)

    async def _async_read_data(self) -> dict[str, float]:
        """Validate firmware and decode all configured register blocks."""
        data = self._entry.data
        host = data.get(CONST_ECOMAIN_HOST)
        port = data.get(CONST_ECOMAIN_PORT, CONF_ECOMAIN_PORT)
        if not host:
            raise UpdateFailed("No host target to connect")

        await self._client.async_set_target(host, port)
        target = (host, port)
        if self._validated_target != target:
            firmware = await self._client.read_holding_registers(
                CONF_ECOMAIN_FIRMWARE_VERSION_REGISTER, 1
            )
            version = firmware.registers[0]
            if version < CONF_ECOMAIN_MIN_FIRMWARE_VERSION:
                message = (
                    f"ecoMain firmware {version} is unsupported; "
                    f"version {CONF_ECOMAIN_MIN_FIRMWARE_VERSION}+ is required"
                )
                if self.firmware_version is None:
                    raise ConfigEntryError(
                        message,
                        translation_domain=DOMAIN,
                        translation_key="unsupported_ecomain_firmware",
                        translation_placeholders={
                            "version": str(version),
                            "minimum": str(CONF_ECOMAIN_MIN_FIRMWARE_VERSION),
                        },
                    )
                raise UpdateFailed(message)
            available = available_local_measurements(version)
            self.specs = [
                spec
                for spec in self._requested_specs
                if spec.measurement_type in available
                or (spec.measurement_type is None and spec.kind in ("power", "energy"))
            ]
            self.firmware_version = version
            self._validated_target = target

        active_specs = self.specs
        if any(spec.device_index for spec in active_specs):
            status_count = (
                CONF_ECOMAIN_SOLAR_DEVICE_INDEX
                if self.firmware_version is not None
                and self.firmware_version >= CONF_ECOMAIN_SOLAR_FIRMWARE_VERSION
                else CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_COUNT
            )
            status = await self._client.read_holding_registers(
                CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_START,
                status_count,
            )
            if any(value not in (0, 1) for value in status.registers):
                raise UpdateFailed("Invalid ecoSub online status response")
            online = {
                index
                for index, value in enumerate(status.registers, start=1)
                if value == 1
            }
            active_specs = [
                spec
                for spec in active_specs
                if spec.device_index == 0 or spec.device_index in online
            ]

        reg_map: dict[int, int] = {}
        for start, count in build_read_blocks(active_specs):
            rr = await self._client.read_holding_registers(start, count)
            reg_map.update(((start + i), r) for i, r in enumerate(rr.registers))

        out: dict[str, float] = {}
        for spec in active_specs:
            if spec.address is None or spec.regs is None:
                continue
            regs = [reg_map[spec.address + i] for i in range(spec.regs)]
            if spec.regs == 1:
                raw = decode_int16(regs, signed=spec.signed)
            elif spec.regs == 2:
                raw = decode_int32_word_swap(regs, signed=spec.signed)
            elif spec.regs == 4:
                raw = decode_int64_word_swap(regs, signed=spec.signed)
            else:
                raise UpdateFailed(f"Unsupported register count: {spec.regs}")
            out[spec.key] = float(raw) * spec.scale
        return out


class EcoMainCloudCoordinator(DataUpdateCoordinator[dict[str, float]]):
    """Coordinator for ecoMain cloud polling."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, api: EnecessApi
    ) -> None:
        """Initialize the coordinator and its entry-owned connection state."""
        super().__init__(
            hass,
            logger=_LOGGER,
            config_entry=entry,
            name="enecess ecoMain Cloud Coordinator",
            update_interval=timedelta(seconds=CONF_CLOUD_UPDATE_INTERVAL),
        )
        self._entry = entry
        self._api = api

        self._token: str = entry.data[CONST_CLOUD_TOKEN]
        self._username: str = entry.data[CONST_CLOUD_USERNAME]
        self._password: str = entry.data[CONST_CLOUD_PASSWORD]
        self._serial: str = entry.data[CONST_ECOMAIN_SERIAL]
        self._slave_map: dict[int, str] = {
            int(index): str(hardware_number)
            for index, hardware_number in entry.data.get(
                CONST_ECOMAIN_CLOUD_SLAVE_MAP, {}
            ).items()
        }

        self.specs = build_entry_specs(entry.data, entry.options)
        self._energy = CloudEnergyStore(hass, entry)
        self._poll_tasks: set[asyncio.Task[object]] = set()

    async def _async_setup(self) -> None:
        """Restore shared totals before the first cloud sample is processed."""
        await self._energy.async_load(self.specs)

    async def async_shutdown(self) -> None:
        """Finish cancelled polls before persisting the entry's final totals."""
        await super().async_shutdown()
        current = asyncio.current_task()
        polls = [task for task in self._poll_tasks if task is not current]
        for task in polls:
            task.cancel()
        if polls:
            await asyncio.gather(*polls, return_exceptions=True)
        await self._energy.async_save()

    async def _refresh_token_and_store(self) -> None:
        token = await self._api.generate_token(self._username, self._password)
        if not token:
            raise EnecessAuthError("Cloud auth succeeded but token missing")

        self._token = token
        if self._entry.data.get(CONST_CLOUD_TOKEN) != token:
            self.hass.config_entries.async_update_entry(
                self._entry, data={**self._entry.data, CONST_CLOUD_TOKEN: token}
            )

    async def _fetch(self) -> dict[int, dict[str, object]]:
        """Fetch raw cloud payload for main + slaves."""
        targets: dict[int, str] = {0: self._serial, **self._slave_map}

        async def request(hardware_number: str) -> dict[str, object] | None:
            try:
                return await self._api.get_passageway(self._token, hardware_number)
            except (EnecessApiError, OSError):
                return None

        requests = [asyncio.create_task(request(hw)) for hw in targets.values()]
        try:
            results = await asyncio.gather(*requests)
        except BaseException as err:
            # Drain the stale attempt before refreshing the account token. A
            # request already cancelling takes precedence over an auth error.
            cancelled = any(task.cancelled() or task.cancelling() for task in requests)
            for task in requests:
                if not task.done() and not task.cancelling():
                    task.cancel()
            await asyncio.gather(*requests, return_exceptions=True)
            if cancelled and not isinstance(err, asyncio.CancelledError):
                raise asyncio.CancelledError from err
            raise

        received = {
            index: result
            for index, result in zip(targets, results, strict=True)
            if result is not None
        }
        if not received:
            raise EnecessApiError("No cloud meter responded successfully")
        return received

    @staticmethod
    def _transform(data: dict[int, dict[str, object]]) -> dict[str, float]:
        values: dict[str, float] = {}

        def _store(key: str, raw: object) -> None:
            if raw is None or isinstance(raw, bool):
                return
            try:
                value = float(raw)
            except (TypeError, ValueError, OverflowError):
                return
            if math.isfinite(value):
                values[key] = value

        def _apply(index: int, hw_data: dict[str, object]) -> None:
            if index == 0:
                prefix = "main"
                main_data = hw_data.get("household_electricity", {}) or {}
                if isinstance(main_data, dict):
                    pwr = main_data.get("power")
                    eng = main_data.get("energy")
                    _store("main_all_power_avg_1m", pwr)
                    _store("main_all_energy_total_1m", eng)
            else:
                prefix = f"sub{index}"

            channels = hw_data.get("ch_info", []) or []
            if not isinstance(channels, list):
                return
            for ch in channels:
                if not isinstance(ch, dict):
                    continue
                raw_ch_no = ch.get("ch_number")
                if isinstance(raw_ch_no, bool) or not isinstance(
                    raw_ch_no, (int, float, str)
                ):
                    continue
                if isinstance(raw_ch_no, float) and not raw_ch_no.is_integer():
                    continue
                try:
                    ch_no = int(raw_ch_no)
                except (ValueError, OverflowError):
                    continue
                if not 0 <= ch_no <= 9:
                    continue
                ch_no += 1
                power = ch.get("power")
                energy = ch.get("energy")
                _store(f"{prefix}_ch{ch_no}_power_avg_1m", power)
                _store(f"{prefix}_ch{ch_no}_energy_total_1m", energy)

        for index, hw_data in sorted(data.items()):
            _apply(index, hw_data)

        return values

    async def _async_update_data(self) -> dict[str, float]:
        if self._shutdown_requested:
            raise asyncio.CancelledError
        task = asyncio.current_task()
        assert task is not None
        self._poll_tasks.add(task)
        try:
            async with asyncio.timeout(CONF_CLOUD_UPDATE_TIMEOUT):
                try:
                    data = await self._fetch()
                except EnecessAuthError:
                    await self._refresh_token_and_store()
                    data = await self._fetch()
                values = self._transform(data)
                # An unreachable meter has not used its first sample after restoration.
                self._energy.async_accumulate(
                    values, [spec for spec in self.specs if spec.device_index in data]
                )
                return values
        except EnecessAuthError as err:
            raise ConfigEntryAuthFailed("Cloud authentication failed") from err
        except (EnecessApiError, OSError, TimeoutError) as err:
            raise UpdateFailed("Cloud request failed") from err
        finally:
            self._poll_tasks.discard(task)
