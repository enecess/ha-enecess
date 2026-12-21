"""Host options drafts and apply changes to existing enecess entries."""

from typing import Any

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult

from ..const import (
    CONST_ADD_MODE,
    CONST_ADD_MODE_CLOUD,
    CONST_ADD_MODE_LOCAL_AUTO,
    CONST_ADD_MODE_LOCAL_MANUAL,
    CONST_CLOUD_TOKEN,
    CONST_DEVICE_ECOPLUG,
    CONST_DEVICE_TYPE,
    CONST_ECOPLUG_DEVICES,
)
from ..ecomain.const import (
    CONST_ECOMAIN_CLOUD_SLAVE_MAP,
    CONST_ECOMAIN_FIRMWARE_VERSION,
    CONST_ECOMAIN_SELECTED_SLAVES,
    CONST_EXTRA_ENTITIES,
    CONST_MEASUREMENT_TYPES,
    CONST_SOLAR_MEASUREMENT_TYPES,
)
from ..ecomain.extras.model import get_entry_extra_entities
from ..ecomain.selection import get_entry_measurement_types, get_entry_slaves
from ..registry import (
    async_remove_deselected_entries,
    async_remove_unconfigured_registry_entries,
)
from .ecomain.calibration import SolarCalibrationFlowMixin
from .ecomain.cloud import CloudOptionsMixin
from .ecomain.extras import ExtraEntityFlowMixin
from .ecomain.formula import FormulaFlowMixin
from .ecomain.installation import SettingsFlowMixin
from .ecomain.local import LocalOptionsMixin
from .ecomain.measurements import MeasurementFlowMixin
from .ecomain.menu import EcoMainOptionsMenuMixin
from .ecoplug import EcoPlugOptionsMixin
from .navigation import FlowNavigationMixin, navigable_step


class EnecessOptionsFlow(
    FlowNavigationMixin,
    EcoMainOptionsMenuMixin,
    LocalOptionsMixin,
    CloudOptionsMixin,
    EcoPlugOptionsMixin,
    MeasurementFlowMixin,
    ExtraEntityFlowMixin,
    FormulaFlowMixin,
    SettingsFlowMixin,
    SolarCalibrationFlowMixin,
    config_entries.OptionsFlow,
):
    """Handle mutable enecess options."""

    _navigation_root = "init"
    _is_options_flow = True

    def __init__(self, entry: config_entries.ConfigEntry) -> None:
        """Initialize the flow state and configuration drafts."""
        self._entry = entry
        self._cloud_token: str | None = entry.data.get(CONST_CLOUD_TOKEN)
        if entry.data.get(CONST_DEVICE_TYPE) == CONST_DEVICE_ECOPLUG:
            self._options: dict[str, Any] = {}
            self._ecoplug_devices: list[dict[str, Any]] = []
            return

        # The frontend translates the overview using the viewer's language.
        self._navigation_root = {
            CONST_ADD_MODE_LOCAL_MANUAL: "init",
            CONST_ADD_MODE_LOCAL_AUTO: "ecomain_auto_options",
            CONST_ADD_MODE_CLOUD: "ecomain_cloud_options",
        }.get(entry.data.get(CONST_ADD_MODE), "ecomain_local_options")
        self._options = {
            **entry.options,
            CONST_MEASUREMENT_TYPES: get_entry_measurement_types(
                entry.data, entry.options
            ),
            CONST_ECOMAIN_SELECTED_SLAVES: get_entry_slaves(entry.data, entry.options),
            CONST_EXTRA_ENTITIES: get_entry_extra_entities(entry.options),
        }
        self._firmware_version = entry.data.get(CONST_ECOMAIN_FIRMWARE_VERSION)
        self._firmware_target = self._local_target
        self._available_slaves: list[str] = []
        self._channel_device: int | None = None
        self._channel_values: dict[str, dict[str, str | None]] = {}
        self._solar_values: dict[str, int | float | list[str]] = {}
        self._cloud_slave_map: dict[int, str] = self._normalize_slave_map(
            entry.data.get(CONST_ECOMAIN_CLOUD_SLAVE_MAP, {})
        )

    @property
    def _formula_context(self):
        return self._measurement_entry_data, self._options

    async def _async_measurements_done(
        self, meter: list[str], solar: list[str] | None
    ) -> FlowResult:
        self._options[CONST_MEASUREMENT_TYPES] = meter
        if solar is not None:
            self._options[CONST_SOLAR_MEASUREMENT_TYPES] = solar
        return await self._show_options_menu()

    async def _async_extras_done(self) -> FlowResult:
        return await self._show_options_menu()

    @property
    def _measurement_entry_data(self) -> dict[str, Any]:
        return {
            **self._entry.data,
            CONST_ECOMAIN_FIRMWARE_VERSION: self._firmware_version
            if self._firmware_target == self._local_target
            else None,
        }

    @property
    def _extra_entities(self) -> list[dict[str, Any]]:
        return self._options[CONST_EXTRA_ENTITIES]

    @_extra_entities.setter
    def _extra_entities(self, value: list[dict[str, Any]]) -> None:
        self._options[CONST_EXTRA_ENTITIES] = value

    @navigable_step
    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Refresh available devices and present the entry options."""
        if self._entry.data.get(CONST_DEVICE_TYPE) == CONST_DEVICE_ECOPLUG:
            return await self.async_step_ecoplug_select(user_input)
        return await self._async_ecomain_options(user_input)

    def _finish_ecoplug_options(self, devices: list[dict[str, str]]) -> FlowResult:
        assert self._cloud_token is not None
        data = {
            **self._entry.data,
            CONST_CLOUD_TOKEN: self._cloud_token,
            CONST_ECOPLUG_DEVICES: devices,
        }
        async_remove_unconfigured_registry_entries(
            self.hass,
            self._entry,
            data=data,
        )
        self.hass.config_entries.async_update_entry(self._entry, data=data)
        return self.async_create_entry(title="", data={})

    def _finish_ecomain_options(self) -> FlowResult:
        verified_data = (
            self._entry.data
            if self._firmware_version is None
            else self._measurement_entry_data
        )
        async_remove_deselected_entries(
            self.hass, self._entry, verified_data, self._options
        )
        self._update_entry_data()
        return self.async_create_entry(title="", data=self._options)

    def _update_entry_data(self) -> None:
        if self._entry.data.get(CONST_ADD_MODE) != CONST_ADD_MODE_CLOUD:
            if (
                self._firmware_version is not None
                and self._firmware_target == self._local_target
            ):
                self.hass.config_entries.async_update_entry(
                    self._entry, data=self._measurement_entry_data
                )
            return

        selected = {
            int(s) for s in self._options.get(CONST_ECOMAIN_SELECTED_SLAVES, [])
        }
        slave_map = {
            idx: hardware_number
            for idx, hardware_number in self._cloud_slave_map.items()
            if idx in selected
        }
        data = {
            **self._entry.data,
            CONST_CLOUD_TOKEN: self._cloud_token
            or self._entry.data.get(CONST_CLOUD_TOKEN),
            CONST_ECOMAIN_CLOUD_SLAVE_MAP: slave_map,
        }
        self.hass.config_entries.async_update_entry(self._entry, data=data)
