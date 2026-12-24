"""Expose the latest ecoSolarMonitor baseline and gap on the solar child."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfPower
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ...const import CONF_SENSOR_DISPLAY_PRECISION, CONST_ADD_MODE_LOCAL
from ..const import CONF_ECOMAIN_SOLAR_DEVICE_INDEX
from ..identity import device_info, sensor_unique_id
from ..selection import SOLAR_BASELINE_POWER
from .calibration import Calibration, power_values

if TYPE_CHECKING:
    from ..access.local.coordinator import EcoMainModbusCoordinator
    from .runtime import SolarCalibrationRuntime

_DIRECT = Calibration(1, 0)


class SolarPowerSensor(CoordinatorEntity, SensorEntity):
    """Calculate one power result from a single successful local snapshot."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: EcoMainModbusCoordinator,
        serial: str,
        key: str,
        runtime: SolarCalibrationRuntime | None,
        *,
        via_device_id: str | None,
    ) -> None:
        """Bind calibrated modes to the entry's runtime and Direct to the raw estimate."""
        super().__init__(coordinator)
        self._runtime = runtime
        self.entity_description = SensorEntityDescription(
            key=key,
            name=key,
            native_unit_of_measurement=UnitOfPower.WATT,
            device_class=SensorDeviceClass.POWER,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=CONF_SENSOR_DISPLAY_PRECISION,
        )
        self._attr_device_info = device_info(
            serial, CONF_ECOMAIN_SOLAR_DEVICE_INDEX, CONST_ADD_MODE_LOCAL, via_device_id
        )
        self._attr_unique_id = sensor_unique_id(
            serial, CONF_ECOMAIN_SOLAR_DEVICE_INDEX, key, CONST_ADD_MODE_LOCAL
        )

    @property
    def available(self) -> bool:
        """Require both readings and a usable baseline."""
        return self.native_value is not None

    @property
    def native_value(self) -> float | None:
        """Use the current line even when the device readings have not changed."""
        data = self.coordinator.data
        if not self.coordinator.last_update_success or data is None:
            return None
        estimated = data.get("solar_estimated_power")
        actual = data.get("solar_actual_power")
        line = self._runtime.line if self._runtime is not None else _DIRECT
        if estimated is None or actual is None or line is None:
            return None
        baseline, gap = power_values(estimated, actual, line)
        if self.entity_description.key == SOLAR_BASELINE_POWER:
            return baseline
        return gap
