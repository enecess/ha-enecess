"""Typed, non-persistent data owned by one enecess config entry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry

if TYPE_CHECKING:
    from .clients.modbus import EnecessModbusClient
    from .ecomain.access.cloud.coordinator import EcoMainCloudCoordinator
    from .ecomain.access.local.coordinator import EcoMainModbusCoordinator
    from .ecomain.solar.runtime import SolarCalibrationRuntime
    from .ecoplug.coordinator import EcoPlugCloudCoordinator


@dataclass
class EnecessRuntimeData:
    """Keep the coordinator and optional owned Modbus connection together."""

    coordinator: (
        EcoMainCloudCoordinator | EcoMainModbusCoordinator | EcoPlugCloudCoordinator
    )
    modbus_client: EnecessModbusClient | None = None
    solar: SolarCalibrationRuntime | None = None


type EnecessConfigEntry = ConfigEntry[EnecessRuntimeData]
