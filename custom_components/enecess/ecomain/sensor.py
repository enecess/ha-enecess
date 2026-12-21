"""Register all ecoMain sensors and expose coordinator measurements."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ..const import CONST_ADD_MODE, CONST_DEVICE_ECOMAIN, CONST_DEVICE_TYPE
from ..runtime import EnecessConfigEntry
from .const import CONST_ECOMAIN_SERIAL
from .extras.model import get_entry_extra_entities
from .extras.sensor import EcoMainExtraSensor
from .identity import device_info, extra_entity_device_index, sensor_unique_id
from .model import EnecessSensorDescription, build_sensor_descriptions
from .selection import build_entry_descriptions, build_entry_specs, calibration_keys
from .solar.sensor import SolarPowerSensor


class EcoMainSensor(CoordinatorEntity, SensorEntity):
    """ecoMain sensor backed by a DataUpdateCoordinator."""

    _attr_has_entity_name = True

    entity_description: EnecessSensorDescription

    def __init__(
        self,
        coordinator,
        mode: str,
        serial: str,
        description: EnecessSensorDescription,
        *,
        via_device_id: str | None = None,
    ) -> None:
        """Bind a measurement to its stable device and entity identities."""
        super().__init__(coordinator)
        self.entity_description = description
        spec = description.spec
        self._attr_device_info = device_info(
            serial, spec.device_index, mode, via_device_id
        )
        self._attr_unique_id = sensor_unique_id(
            serial, spec.device_index, spec.key, mode
        )

    @property
    def available(self) -> bool:
        """Require a value in the current successful device snapshot."""
        return self.coordinator.last_update_success and self.native_value is not None

    @property
    def native_value(self):
        """Return the current decoded measurement from the coordinator."""
        return (self.coordinator.data or {}).get(self.entity_description.key)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EnecessConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ecoMain sensors from config entry."""
    entry_data = entry.data
    device_type = entry_data.get(CONST_DEVICE_TYPE)
    mode = entry_data.get(CONST_ADD_MODE)
    serial = entry_data.get(CONST_ECOMAIN_SERIAL)
    runtime = entry.runtime_data
    coordinator = runtime.coordinator
    specs = getattr(coordinator, "specs", None)
    if specs is None:
        if device_type == CONST_DEVICE_ECOMAIN:
            specs = build_entry_specs(entry.data, entry.options)
        else:
            return

    descs = build_sensor_descriptions(specs)
    source_descs = build_entry_descriptions(entry.data, entry.options)
    configured_descs = build_entry_descriptions(
        entry.data, entry.options, include_unsupported=True
    )
    extras = []
    for extra in get_entry_extra_entities(entry.options):
        if not isinstance(extra.get("key"), str) or not extra["key"]:
            continue
        if extra.get("operation") == "formula":
            extras.append((extra, None, 0))
            continue
        sources = extra.get("sources") or []
        if not sources:
            continue
        source_desc = next(
            (desc for desc in source_descs if desc.key == sources[0]), None
        )
        if source_desc is None:
            continue
        extras.append(
            (extra, source_desc, extra_entity_device_index(configured_descs, extra))
        )

    via_device_id = None
    device_indices = [desc.spec.device_index for desc in descs]
    device_indices.extend(device_index for _, _, device_index in extras)
    if any(device_indices):
        supports_via_device_id = "via_device_id" in DeviceInfo.__annotations__
        # Older HA resolves the identifier once the first master sensor registers.
        if supports_via_device_id or device_indices[0]:
            info = device_info(serial, 0, mode, None)
            device_registry = dr.async_get(hass)
            master = device_registry.async_get_or_create(
                config_entry_id=entry.entry_id,
                **(info if isinstance(info, dict) else info.as_dict()),
            )
            if supports_via_device_id:
                via_device_id = master.id

    entities: list[SensorEntity] = [
        EcoMainSensor(coordinator, mode, serial, desc, via_device_id=via_device_id)
        for desc in descs
    ]
    entities.extend(
        SolarPowerSensor(
            coordinator, serial, key, runtime.solar, via_device_id=via_device_id
        )
        for key in calibration_keys(entry_data, entry.options)
    )
    entities.extend(
        EcoMainExtraSensor(
            coordinator,
            mode,
            serial,
            extra,
            source_desc,
            device_index,
            via_device_id=via_device_id,
        )
        for extra, source_desc, device_index in extras
    )

    async_add_entities(entities)
