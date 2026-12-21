"""Describe ecoMain register specifications and shared sensor metadata."""

from dataclasses import dataclass
from decimal import Decimal

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntityDescription,
    SensorStateClass,
)

from ..const import CONF_SENSOR_DISPLAY_PRECISION


@dataclass(frozen=True)
class RegisterSpec:
    """Describe one physical register reading or derived cloud measurement."""

    key: str
    kind: str
    device_index: int
    address: int | None = None
    regs: int | None = None
    scale: float = 1.0
    source_key: str | None = None
    measurement_type: str | None = None
    signed: bool = False


@dataclass(frozen=True, kw_only=True)
class EnecessSensorDescription(SensorEntityDescription):
    """Sensor description extended with register/spec metadata."""

    spec: RegisterSpec


def build_sensor_descriptions(
    specs: list[RegisterSpec],
) -> list[EnecessSensorDescription]:
    """Convert register metadata to HA units and statistics semantics."""
    metadata = {
        "power": ("W", SensorDeviceClass.POWER),
        "energy": ("Wh", SensorDeviceClass.ENERGY),
        "energy_accumulated": ("Wh", SensorDeviceClass.ENERGY),
        "energy_delta": ("Wh", None),
        "reactive_energy": ("varh", SensorDeviceClass.REACTIVE_ENERGY),
        "apparent_energy": ("VAh", None),
        "apparent_power": ("VA", SensorDeviceClass.APPARENT_POWER),
        "reactive_power": ("var", SensorDeviceClass.REACTIVE_POWER),
        "voltage": ("V", SensorDeviceClass.VOLTAGE),
        "current": ("A", SensorDeviceClass.CURRENT),
        "power_factor": (None, SensorDeviceClass.POWER_FACTOR),
        "frequency": ("Hz", SensorDeviceClass.FREQUENCY),
        "irradiance": ("W/m²", SensorDeviceClass.IRRADIANCE),
        "temperature": ("°C", SensorDeviceClass.TEMPERATURE),
        "tilt_angle": ("°", None),
        "performance_ratio": ("%", None),
    }
    descriptions = []
    for spec in specs:
        unit, device_class = metadata[spec.kind]
        state_class = SensorStateClass.MEASUREMENT
        if spec.measurement_type in (
            "solar_yesterday_performance_ratio",
            "solar_yesterday_estimated_energy",
            "solar_yesterday_actual_energy",
            "solar_today_performance_ratio",
        ):
            state_class = None
        elif spec.kind in (
            "energy",
            "energy_accumulated",
            "reactive_energy",
            "apparent_energy",
        ):
            state_class = SensorStateClass.TOTAL_INCREASING
        elif spec.kind == "energy_delta":
            state_class = None
        descriptions.append(
            EnecessSensorDescription(
                key=spec.key,
                name=spec.key,
                native_unit_of_measurement=unit,
                device_class=device_class,
                state_class=state_class,
                suggested_display_precision=(
                    CONF_SENSOR_DISPLAY_PRECISION
                    if spec.address is None
                    else max(
                        0, -Decimal(str(spec.scale)).normalize().as_tuple().exponent
                    )
                ),
                spec=spec,
            )
        )
    return descriptions
