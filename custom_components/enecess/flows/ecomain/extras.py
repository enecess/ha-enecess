"""Build ecoMain source choices for derived entity forms."""

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass

from ...ecomain.selection import build_entry_descriptions


def build_source_options(
    entry_data: dict[str, Any],
    entry_options: dict[str, Any] | None,
    *,
    source_kind: str,
    power_only: bool = False,
) -> dict[str, str]:
    """Return selectable source key labels for extra entities."""
    device_class = {
        "power": SensorDeviceClass.POWER,
        "energy": SensorDeviceClass.ENERGY,
    }.get(source_kind)
    if device_class is None or (power_only and source_kind != "power"):
        return {}
    return {
        desc.key: desc.name or desc.key
        for desc in build_entry_descriptions(entry_data, entry_options)
        if desc.device_class == device_class
    }
