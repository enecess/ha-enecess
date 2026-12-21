"""Maintain generated titles and remove stale integration registry entries."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import (
    CONST_ADD_MODE,
    CONST_ADD_MODE_CLOUD,
    CONST_CLOUD_USERNAME,
    CONST_DEVICE_ECOMAIN,
    CONST_DEVICE_ECOPLUG,
    CONST_DEVICE_TYPE,
    CONST_ECOPLUG_DEVICES,
    DOMAIN,
)
from .ecomain.const import CONST_ECOMAIN_SERIAL
from .ecomain.identity import (
    build_entry_device_identifiers,
    build_entry_sensor_unique_ids,
)
from .ecoplug.model import device_identifier, sensor_unique_id, switch_unique_id


def normalize_entry_title(data: dict[str, Any], title: str) -> str:
    """Update only integration-generated legacy product titles."""
    if data.get(CONST_DEVICE_TYPE) == CONST_DEVICE_ECOPLUG:
        legacy = f"EcoPlug ({data.get(CONST_CLOUD_USERNAME)})"
        replacement = f"ecoPlug ({data.get(CONST_CLOUD_USERNAME)})"
    elif data.get(CONST_DEVICE_TYPE) == CONST_DEVICE_ECOMAIN:
        mode = "Cloud" if data.get(CONST_ADD_MODE) == CONST_ADD_MODE_CLOUD else "Local"
        suffix = f"{data.get(CONST_ECOMAIN_SERIAL)} ({mode})"
        legacy, replacement = f"EcoMain {suffix}", f"ecoMain {suffix}"
    else:
        return title
    return replacement if title == legacy else title


def device_is_exclusively_owned(device: dr.DeviceEntry, entry_id: str) -> bool:
    """Check ownership on both single-owner and shared device registries."""
    owner = getattr(device, "config_entry_id", None)
    if owner is not None:
        return owner == entry_id
    return getattr(device, "config_entries", None) == {entry_id}


def async_remove_deselected_entries(
    hass: HomeAssistant,
    entry: ConfigEntry,
    data: dict[str, Any],
    options: dict[str, Any],
) -> None:
    """Remove only ecoMain identities dropped by the submitted options."""
    old_unique_ids = build_entry_sensor_unique_ids(entry.data, entry.options)
    new_unique_ids = build_entry_sensor_unique_ids(data, options)
    stale_unique_ids = old_unique_ids - new_unique_ids
    if stale_unique_ids:
        registry = er.async_get(hass)
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
            if (
                entity.domain == Platform.SENSOR
                and entity.platform == DOMAIN
                and entity.unique_id in stale_unique_ids
            ):
                registry.async_remove(entity.entity_id)

    old_identifiers = build_entry_device_identifiers(entry.data, entry.options)
    new_identifiers = build_entry_device_identifiers(data, options)
    stale_identifiers = old_identifiers - new_identifiers
    if not stale_identifiers:
        return

    device_registry = dr.async_get(hass)
    for device_entry in dr.async_entries_for_config_entry(
        device_registry, entry.entry_id
    ):
        if (
            not device_entry.identifiers.isdisjoint(stale_identifiers)
            and device_entry.identifiers.isdisjoint(new_identifiers)
            and device_is_exclusively_owned(device_entry, entry.entry_id)
        ):
            device_registry.async_remove_device(device_entry.id)


def async_remove_unconfigured_registry_entries(
    hass: HomeAssistant,
    entry: ConfigEntry,
    *,
    data: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
) -> None:
    """Remove stale registry entries for the configured device type."""
    entry_data = entry.data if data is None else data
    entry_options = entry.options if options is None else options
    device_type = entry_data.get(CONST_DEVICE_TYPE)
    if device_type == CONST_DEVICE_ECOPLUG:
        serials = [
            str(device["hardware_number"])
            for device in entry_data.get(CONST_ECOPLUG_DEVICES, [])
        ]
        expected_unique_ids = {
            unique_id
            for serial in serials
            for unique_id in (
                sensor_unique_id(serial, "power_rt"),
                sensor_unique_id(serial, "energy_total"),
                switch_unique_id(serial),
            )
        }
        expected_identifiers = {device_identifier(serial) for serial in serials}
        prefix = "ecoplug:"
        entity_domains = (Platform.SENSOR, Platform.SWITCH)
    else:
        expected_unique_ids = build_entry_sensor_unique_ids(
            entry_data,
            entry_options,
        )
        expected_identifiers = build_entry_device_identifiers(
            entry_data,
            entry_options,
        )
        prefix = "ecomain:"
        entity_domains = (Platform.SENSOR,)

    entity_registry = er.async_get(hass)
    for entity_entry in er.async_entries_for_config_entry(
        entity_registry,
        entry.entry_id,
    ):
        if entity_entry.domain not in entity_domains:
            continue
        unique_id = str(entity_entry.unique_id)
        if unique_id.startswith(prefix) and unique_id not in expected_unique_ids:
            entity_registry.async_remove(entity_entry.entity_id)

    identifiers_match = all if device_type == CONST_DEVICE_ECOPLUG else any
    device_registry = dr.async_get(hass)
    for device_entry in dr.async_entries_for_config_entry(
        device_registry,
        entry.entry_id,
    ):
        identifiers = device_entry.identifiers
        if (
            identifiers
            and identifiers.isdisjoint(expected_identifiers)
            and identifiers_match(
                identifier[0] == DOMAIN and str(identifier[1]).startswith(prefix)
                for identifier in identifiers
            )
            and device_is_exclusively_owned(device_entry, entry.entry_id)
        ):
            device_registry.async_remove_device(device_entry.id)
