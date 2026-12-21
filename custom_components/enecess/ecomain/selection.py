"""Resolve ecoMain entry selections against local firmware and cloud capabilities."""

from typing import Any

from ..const import CONST_ADD_MODE, CONST_ADD_MODE_CLOUD
from .const import (
    CONF_ECOMAIN_EXTENDED_FIRMWARE_VERSION,
    CONF_ECOMAIN_SOLAR_DEVICE_INDEX,
    CONF_ECOMAIN_SOLAR_FIRMWARE_VERSION,
    CONST_ECOMAIN_FIRMWARE_VERSION,
    CONST_ECOMAIN_SELECTED_SLAVES,
    CONST_MEASUREMENT_TYPES,
    CONST_SOLAR_MEASUREMENT_TYPES,
)
from .meter.model import (
    DEFAULT_CLOUD_MEASUREMENTS,
    DEFAULT_LOCAL_MEASUREMENTS,
    LOCAL_MEASUREMENTS,
    build_meter_specs,
    build_specs_cloud,
    normalize_slaves,
)
from .model import EnecessSensorDescription, RegisterSpec, build_sensor_descriptions
from .solar.model import (
    DEFAULT_SOLAR_MEASUREMENTS,
    SOLAR_MEASUREMENTS,
    build_solar_specs,
)


def get_entry_slaves(
    entry_data: dict[str, Any], entry_options: dict[str, Any] | None = None
) -> list[int]:
    """Return selected slaves, preferring mutable options."""
    entry_options = entry_options or {}
    return entry_options.get(
        CONST_ECOMAIN_SELECTED_SLAVES, entry_data.get(CONST_ECOMAIN_SELECTED_SLAVES, [])
    )


def get_entry_measurement_types(
    entry_data: dict[str, Any], entry_options: dict[str, Any] | None = None
) -> list[str]:
    """Keep pre-selection entries on their original set of measurements."""
    defaults = (
        DEFAULT_CLOUD_MEASUREMENTS
        if entry_data.get(CONST_ADD_MODE) == CONST_ADD_MODE_CLOUD
        else DEFAULT_LOCAL_MEASUREMENTS
    )
    return list((entry_options or {}).get(CONST_MEASUREMENT_TYPES, defaults))


def get_entry_solar_measurement_types(
    entry_options: dict[str, Any] | None = None,
) -> list[str]:
    """Use solar defaults only when no explicit selection has been saved."""
    return list(
        (entry_options or {}).get(
            CONST_SOLAR_MEASUREMENT_TYPES, DEFAULT_SOLAR_MEASUREMENTS
        )
    )


def available_local_measurements(firmware_version: int | None) -> tuple[str, ...]:
    """Expose extended registers only after confirming compatible firmware."""
    if (
        firmware_version is not None
        and firmware_version >= CONF_ECOMAIN_SOLAR_FIRMWARE_VERSION
    ):
        return (*LOCAL_MEASUREMENTS, *SOLAR_MEASUREMENTS)
    if (
        firmware_version is not None
        and firmware_version >= CONF_ECOMAIN_EXTENDED_FIRMWARE_VERSION
    ):
        return LOCAL_MEASUREMENTS
    return DEFAULT_LOCAL_MEASUREMENTS


def build_specs_local(
    slaves=None, measurement_types=None, solar_measurement_types=None
) -> list[RegisterSpec]:
    """Build requested meter and solar registers before capability filtering."""
    devices = normalize_slaves(slaves)
    specs = build_meter_specs(devices, measurement_types)
    if CONF_ECOMAIN_SOLAR_DEVICE_INDEX in devices:
        specs.extend(build_solar_specs(solar_measurement_types))
    return specs


def build_entry_specs(
    entry_data: dict[str, Any],
    entry_options: dict[str, Any] | None = None,
    *,
    include_unsupported: bool = False,
) -> list[RegisterSpec]:
    """Build ecoMain specs using mutable options where applicable."""
    slaves = get_entry_slaves(entry_data, entry_options)
    measurements = get_entry_measurement_types(entry_data, entry_options)
    if entry_data.get(CONST_ADD_MODE) == CONST_ADD_MODE_CLOUD:
        return build_specs_cloud(slaves, measurements)
    solar_measurements = get_entry_solar_measurement_types(entry_options)
    if not include_unsupported:
        available = available_local_measurements(
            entry_data.get(CONST_ECOMAIN_FIRMWARE_VERSION)
        )
        measurements = [item for item in measurements if item in available]
        solar_measurements = [item for item in solar_measurements if item in available]
    return build_specs_local(slaves, measurements, solar_measurements)


def build_entry_descriptions(
    entry_data: dict[str, Any],
    entry_options: dict[str, Any] | None = None,
    *,
    include_unsupported: bool = False,
) -> list[EnecessSensorDescription]:
    """Build ecoMain sensor descriptions using mutable options."""
    return build_sensor_descriptions(
        build_entry_specs(
            entry_data, entry_options, include_unsupported=include_unsupported
        )
    )
