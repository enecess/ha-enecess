"""Poll ecoMain measurements over Modbus."""

import asyncio
from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from ....clients.modbus import EnecessModbusClient
from ....const import (
    CONF_ECOMAIN_PORT,
    CONF_LOCAL_UPDATE_INTERVAL,
    CONF_LOCAL_UPDATE_TIMEOUT,
    CONST_LOCAL_UPDATE_INTERVAL,
    DOMAIN,
)
from ...const import (
    CONF_ECOMAIN_FIRMWARE_VERSION_REGISTER,
    CONF_ECOMAIN_MIN_FIRMWARE_VERSION,
    CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_COUNT,
    CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_START,
    CONF_ECOMAIN_SOLAR_DEVICE_INDEX,
    CONF_ECOMAIN_SOLAR_FIRMWARE_VERSION,
    CONST_ECOMAIN_HOST,
    CONST_ECOMAIN_PORT,
)
from ...model import RegisterSpec
from ...selection import available_local_measurements
from .registers import IO_ERRORS, build_read_blocks, decode_registers

_LOGGER = logging.getLogger(__name__)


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
        except IO_ERRORS as err:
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

        registers: dict[int, int] = {}
        for start, count in build_read_blocks(active_specs):
            response = await self._client.read_holding_registers(start, count)
            registers.update(enumerate(response.registers, start=start))

        try:
            return decode_registers(active_specs, registers)
        except ValueError as err:
            raise UpdateFailed(str(err)) from err
