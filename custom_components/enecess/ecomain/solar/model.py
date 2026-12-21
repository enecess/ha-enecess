"""Define ecoSolarMonitor measurements, register layout and calibration options."""

from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from ..const import CONF_ECOMAIN_SOLAR_DEVICE_INDEX, CONST_SOLAR_CALIBRATION
from ..model import RegisterSpec

# Measurement: address, width, scale, signed, kind.
_SOLAR_LAYOUT = {
    "solar_irradiance": (4000, 1, 0.1, True, "irradiance"),
    "solar_tilt_angle": (4004, 1, 0.1, True, "tilt_angle"),
    "solar_module_temperature": (4002, 1, 0.1, True, "temperature"),
    "solar_actual_power": (4008, 2, 0.01, True, "power"),
    "solar_estimated_power": (4006, 2, 0.01, True, "power"),
    "solar_performance_ratio": (4005, 1, 0.1, True, "performance_ratio"),
    "solar_actual_energy": (4014, 4, 0.001, False, "energy"),
    "solar_estimated_energy": (4010, 4, 0.001, False, "energy"),
    "solar_yesterday_performance_ratio": (4018, 1, 0.1, True, "performance_ratio"),
    "solar_yesterday_estimated_energy": (4019, 4, 0.001, False, "energy"),
    "solar_yesterday_actual_energy": (4023, 4, 0.001, False, "energy"),
    "solar_today_performance_ratio": (4027, 1, 0.1, True, "performance_ratio"),
    "solar_today_estimated_energy": (4028, 4, 0.001, False, "energy"),
    "solar_today_actual_energy": (4032, 4, 0.001, False, "energy"),
}
SOLAR_MEASUREMENTS = tuple(_SOLAR_LAYOUT)
DEFAULT_SOLAR_MEASUREMENTS = SOLAR_MEASUREMENTS[:5]

type CalibrationMode = Literal["off", "direct", "auto"]
type CalibrationPeriod = Literal["3", "7", "14", "system"]


@dataclass(frozen=True)
class CalibrationOptions:
    """User preferences independent of Recorder availability or retention."""

    mode: CalibrationMode = "off"
    period: CalibrationPeriod | None = None
    since: datetime | None = None


def calibration_options(options: Mapping[str, object]) -> CalibrationOptions:
    """Read saved limits once, disabling Auto if a malformed limit would widen it."""
    saved = options.get(CONST_SOLAR_CALIBRATION)
    if not isinstance(saved, Mapping):
        return CalibrationOptions()

    mode = saved.get("mode")
    period = saved.get("period")
    raw_since = saved.get("since")
    since = None
    if isinstance(raw_since, str):
        with suppress(ValueError):
            parsed = datetime.fromisoformat(raw_since)
            if parsed.tzinfo is not None:
                since = parsed.astimezone(UTC)

    valid_period = period in (None, "3", "7", "14", "system")
    if mode not in ("direct", "auto") or (
        mode == "auto"
        and (not valid_period or (raw_since is not None and since is None))
    ):
        mode = "off"
    return CalibrationOptions(mode, period if valid_period else None, since)


def build_solar_specs(solar_measurement_types: list[str] | None) -> list[RegisterSpec]:
    """Build registers for the selected solar measurements."""
    selected = set(
        DEFAULT_SOLAR_MEASUREMENTS
        if solar_measurement_types is None
        else solar_measurement_types
    )
    return [
        RegisterSpec(
            key=measurement,
            kind=kind,
            device_index=CONF_ECOMAIN_SOLAR_DEVICE_INDEX,
            address=address,
            regs=width,
            scale=scale,
            measurement_type=measurement,
            signed=signed,
        )
        for measurement, (address, width, scale, signed, kind) in _SOLAR_LAYOUT.items()
        if measurement in selected
    ]
