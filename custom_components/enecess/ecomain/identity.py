"""Share ecoMain device ownership and stable IDs across setup and cleanup."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo

from ..const import CONST_ADD_MODE, CONST_ADD_MODE_CLOUD, CONST_ADD_MODE_LOCAL, DOMAIN
from .const import CONF_ECOMAIN_SOLAR_DEVICE_INDEX, CONST_ECOMAIN_SERIAL
from .extras.model import get_entry_extra_entities
from .model import EnecessSensorDescription
from .selection import build_entry_descriptions, calibration_keys, get_entry_slaves


def _mode_key(mode: str) -> str:
    """Map both automatic and manual local setup to the same identity."""
    return (
        CONST_ADD_MODE_CLOUD if mode == CONST_ADD_MODE_CLOUD else CONST_ADD_MODE_LOCAL
    )


def sensor_unique_id(serial: str, idx: int, key: str, mode: str) -> str:
    """Build the unique ID used by ecoMain sensor entities."""
    sub = f":sub_{idx}" if idx != 0 else ""
    return f"ecomain:{serial}{sub}:key_{key}:mode_{_mode_key(mode)}"


def device_identifier(serial: str, idx: int, mode: str) -> tuple[str, str]:
    """Build the identifier for the master or one of its children."""
    sub = f":sub_{idx}" if idx != 0 else ""
    return DOMAIN, f"ecomain:{serial}{sub}:mode_{_mode_key(mode)}"


def device_info(
    serial: str, idx: int, mode: str, via_device_id: str | None
) -> DeviceInfo:
    """Describe a master or child using the parent link supported by HA."""
    identifiers = {device_identifier(serial, idx, mode)}
    label = _mode_key(mode).title()
    if idx == 0:
        return DeviceInfo(
            identifiers=identifiers,
            manufacturer="enecess",
            model="ecoMain",
            name=f"ecoMain {serial} ({label})",
        )
    solar = idx == CONF_ECOMAIN_SOLAR_DEVICE_INDEX
    return DeviceInfo(
        identifiers=identifiers,
        manufacturer="enecess",
        model="ecoSolarMonitor" if solar else "ecoSub",
        name=f"ecoSolarMonitor {serial} ({label})"
        if solar
        else f"ecoSub {serial} #{idx} ({label})",
        **(
            {"via_device_id": via_device_id}
            if via_device_id is not None
            else {"via_device": device_identifier(serial, 0, mode)}
        ),
    )


def build_entry_device_identifiers(
    entry_data: dict[str, Any],
    entry_options: dict[str, Any] | None = None,
) -> set[tuple[str, str]]:
    """Build all device identifiers expected for an entry."""
    serial = str(entry_data.get(CONST_ECOMAIN_SERIAL))
    mode = str(entry_data.get(CONST_ADD_MODE))
    identifiers = {device_identifier(serial, 0, mode)}
    identifiers.update(
        device_identifier(serial, int(slave), mode)
        for slave in get_entry_slaves(entry_data, entry_options)
    )
    return identifiers


def build_entry_sensor_unique_ids(
    entry_data: dict[str, Any],
    entry_options: dict[str, Any] | None = None,
) -> set[str]:
    """Keep configured identities independent of temporary device capabilities."""
    serial = str(entry_data.get(CONST_ECOMAIN_SERIAL))
    mode = str(entry_data.get(CONST_ADD_MODE))
    descriptions = build_entry_descriptions(
        entry_data, entry_options, include_unsupported=True
    )
    unique_ids = {
        sensor_unique_id(serial, desc.spec.device_index, desc.spec.key, mode)
        for desc in descriptions
    }
    unique_ids.update(
        sensor_unique_id(serial, CONF_ECOMAIN_SOLAR_DEVICE_INDEX, key, mode)
        for key in calibration_keys(entry_data, entry_options, include_unsupported=True)
    )
    unique_ids.update(
        sensor_unique_id(
            serial,
            extra_entity_device_index(descriptions, extra),
            str(extra.get("key")),
            mode,
        )
        for extra in get_entry_extra_entities(entry_options)
        if extra.get("key")
    )
    return unique_ids


def extra_entity_device_index(
    descriptions: list[EnecessSensorDescription],
    extra: dict[str, Any],
) -> int:
    """Keep formulas and mixed-device aggregates on the master."""
    if extra.get("operation") == "formula":
        return 0
    desc_by_key = {desc.key: desc for desc in descriptions}
    indices = {
        desc_by_key[source].spec.device_index
        for source in (extra.get("sources") or [])
        if source in desc_by_key
    }
    if len(indices) == 1:
        return next(iter(indices))
    return 0
