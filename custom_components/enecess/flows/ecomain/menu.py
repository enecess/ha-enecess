"""Build ecoMain menus and route setup and options actions."""

from typing import Any

from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.selector import SelectSelectorMode
import voluptuous as vol

from ...const import (
    CONF_LOCAL_UPDATE_INTERVAL,
    CONF_LOCAL_UPDATE_INTERVAL_CHOICES,
    CONST_ADD_MODE,
    CONST_ADD_MODE_CLOUD,
    CONST_ADD_MODE_LOCAL_AUTO,
    CONST_ADD_MODE_LOCAL_MANUAL,
    CONST_DEVICE_TYPE,
    CONST_LOCAL_UPDATE_INTERVAL,
)
from ...ecomain.const import (
    CONF_ECOMAIN_AVAILABLE_SLAVES,
    CONF_ECOMAIN_PHASE_FIRMWARE_VERSION,
    CONF_ECOMAIN_SOLAR_DEVICE_INDEX,
    CONST_ECOMAIN_SELECTED_SLAVES,
    CONST_ECOMAIN_SERIAL,
    CONST_EXTRA_ACTION,
    CONST_EXTRA_ACTION_ADD_AGGREGATE,
    CONST_EXTRA_ACTION_ADD_TRANSFORM,
    CONST_EXTRA_ACTION_FINISH,
    CONST_EXTRA_ACTION_REMOVE,
    CONST_EXTRA_ENTITIES,
    CONST_MEASUREMENT_TYPES,
    CONST_SOLAR_MEASUREMENT_TYPES,
)
from ...ecomain.extras.model import selection_removes_extra_sources
from ...ecomain.selection import get_entry_measurement_types
from ..navigation import navigable_step
from .measurements import has_measurements, removes_calibration_sources


def id_dropdown(options: dict[str, str]) -> selector.SelectSelector:
    """Show ordered labels while submitting the selected device or entity ID."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[{"value": key, "label": label} for key, label in options.items()],
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


def modbus_polling_fields(
    interval: int,
) -> dict[vol.Required, selector.SelectSelector]:
    """Offer the local polling interval with translated units."""
    return {
        vol.Required(
            CONST_LOCAL_UPDATE_INTERVAL, default=str(interval)
        ): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[str(value) for value in CONF_LOCAL_UPDATE_INTERVAL_CHOICES],
                translation_key=CONST_LOCAL_UPDATE_INTERVAL,
                mode=SelectSelectorMode.DROPDOWN,
            )
        ),
    }


class EcoMainSetupMenuMixin:
    """Choose access mode and collect the initial measurement and extra drafts."""

    @navigable_step
    async def async_step_ecomain_mode(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Select cloud access or local discovery for ecoMain."""
        if user_input is None:
            return self.async_show_form(  # type: ignore[return-value]
                step_id="ecomain_mode",
                data_schema=vol.Schema(
                    {
                        vol.Required(
                            CONST_ADD_MODE, default=CONST_ADD_MODE_LOCAL_AUTO
                        ): selector.SelectSelector(
                            selector.SelectSelectorConfig(
                                options=[
                                    CONST_ADD_MODE_LOCAL_AUTO,
                                    CONST_ADD_MODE_LOCAL_MANUAL,
                                    CONST_ADD_MODE_CLOUD,
                                ],
                                translation_key=CONST_ADD_MODE,
                                mode=SelectSelectorMode.LIST,
                            )
                        )
                    }
                ),
            )

        mode = user_input[CONST_ADD_MODE]
        self._mode = mode
        if mode == CONST_ADD_MODE_LOCAL_AUTO:
            return await self.async_step_ecomain_auto_scan()  # type: ignore[return-value]
        if mode == CONST_ADD_MODE_LOCAL_MANUAL:
            return await self.async_step_ecomain_manual()  # type: ignore[return-value]
        if mode == CONST_ADD_MODE_CLOUD:
            return await self.async_step_ecomain_cloud_login()  # type: ignore[return-value]
        return self.async_abort(reason="unsupported_add_mode")  # type: ignore[return-value]

    async def _async_measurements_done(
        self, meter: list[str], solar: list[str] | None
    ) -> FlowResult:
        self._measurement_types = meter
        self._solar_measurement_types = solar
        return await self.async_step_extra_entities()

    @navigable_step
    async def async_step_extra_entities(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose an additional entity operation or finish configuration."""
        if user_input is None:
            return self._show_extra_entities_menu("extra_entities")

        action = user_input.get(CONST_EXTRA_ACTION)
        if action == "add_formula":
            self._reset_formula()
            return await self.async_step_extra_formula()
        if action == "edit_formula":
            return await self.async_step_extra_formula_edit()
        if action == CONST_EXTRA_ACTION_ADD_TRANSFORM:
            return await self.async_step_extra_transform()
        if action == CONST_EXTRA_ACTION_ADD_AGGREGATE:
            return await self.async_step_extra_aggregate_kind()
        if action == CONST_EXTRA_ACTION_REMOVE:
            return await self.async_step_extra_remove()
        return await self._create_config_entry()

    @property
    def _formula_context(self):
        return self._entry_data, self._options_data()

    async def _async_extras_done(self) -> FlowResult:
        return self._show_extra_entities_menu("extra_entities")

    def _options_data(self) -> dict[str, Any]:
        interval = self._ecomain_local_config.get(
            CONST_LOCAL_UPDATE_INTERVAL, CONF_LOCAL_UPDATE_INTERVAL
        )
        return {
            **(
                {CONST_LOCAL_UPDATE_INTERVAL: interval}
                if self._mode != CONST_ADD_MODE_CLOUD
                and interval != CONF_LOCAL_UPDATE_INTERVAL
                else {}
            ),
            **(
                {CONST_SOLAR_MEASUREMENT_TYPES: list(self._solar_measurement_types)}
                if self._solar_measurement_types is not None
                else {}
            ),
            CONST_ECOMAIN_SELECTED_SLAVES: self._entry_data.get(
                CONST_ECOMAIN_SELECTED_SLAVES, []
            ),
            CONST_EXTRA_ENTITIES: self._extra_entities,
            CONST_MEASUREMENT_TYPES: list(self._measurement_types)
            if self._measurement_types is not None
            else get_entry_measurement_types(self._entry_data),
        }

    def _show_extra_entities_menu(self, step_id: str) -> FlowResult:
        actions = self._extra_creation_actions()
        if self._extra_entities:
            actions.append(CONST_EXTRA_ACTION_REMOVE)
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONST_EXTRA_ACTION, default=CONST_EXTRA_ACTION_FINISH
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=actions,
                            translation_key=CONST_EXTRA_ACTION,
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
            **self._extra_form_details,
        )

    def _normalize_slaves(self, slaves: list[str] | None) -> list[int]:
        if not slaves:
            return []
        allowed = set(CONF_ECOMAIN_AVAILABLE_SLAVES)
        if self._mode != CONST_ADD_MODE_CLOUD:
            allowed.add(str(CONF_ECOMAIN_SOLAR_DEVICE_INDEX))
        return sorted({int(s) for s in slaves if s in allowed})


class EcoMainOptionsMenuMixin:
    """Route the mode-specific options menus and update pending selections."""

    @navigable_step
    async def async_step_ecomain_auto_options(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle options for an automatically discovered ecoMain."""
        return await self.async_step_init(user_input)

    @navigable_step
    async def async_step_ecomain_local_options(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle local options when the original add method is unknown."""
        return await self.async_step_init(user_input)

    @navigable_step
    async def async_step_ecomain_cloud_options(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the separately titled cloud options form."""
        return await self.async_step_init(user_input)

    async def _async_ecomain_options(
        self, user_input: dict[str, Any] | None
    ) -> FlowResult:
        if user_input is None:
            errors = await self._async_refresh_available_slaves()
            return await self._show_options_menu(errors)

        if CONST_LOCAL_UPDATE_INTERVAL in user_input:
            interval = int(user_input[CONST_LOCAL_UPDATE_INTERVAL])
            if interval != self._options.get(
                CONST_LOCAL_UPDATE_INTERVAL, CONF_LOCAL_UPDATE_INTERVAL
            ):
                self._options[CONST_LOCAL_UPDATE_INTERVAL] = interval
        if CONST_ECOMAIN_SELECTED_SLAVES in user_input:
            selected = sorted(
                int(index) for index in user_input[CONST_ECOMAIN_SELECTED_SLAVES]
            )
            proposed = {**self._options, CONST_ECOMAIN_SELECTED_SLAVES: selected}
            if removes_calibration_sources(self._entry.data, self._options, proposed):
                return await self._show_options_menu({"base": "solar_in_use"})
            if selection_removes_extra_sources(
                self._entry.data, self._options, proposed
            ):
                return await self._show_options_menu({"base": "slave_in_use"})
            if not has_measurements(self._entry.data, proposed):
                return await self._show_options_menu(
                    {"base": "no_measurements_selected"}
                )
            self._options[CONST_ECOMAIN_SELECTED_SLAVES] = selected
        action = user_input[CONST_EXTRA_ACTION]
        if action == "add_formula":
            self._reset_formula()
            return await self.async_step_extra_formula()
        if action == "edit_formula":
            return await self.async_step_extra_formula_edit()
        if action == "measurement_types":
            return await self.async_step_measurement_types()
        if action == "channel_configuration":
            self._channel_device = None
            self._channel_values = {}
            return await self.async_step_channel_device()
        if action == "solar_configuration":
            self._solar_values = {}
            return await self.async_step_solar_configuration()
        if action == "solar_calibration":
            return await self.async_step_solar_calibration()
        if action == CONST_EXTRA_ACTION_ADD_TRANSFORM:
            return await self.async_step_extra_transform()
        if action == CONST_EXTRA_ACTION_ADD_AGGREGATE:
            return await self.async_step_extra_aggregate_kind()
        if action == CONST_EXTRA_ACTION_REMOVE:
            return await self.async_step_extra_remove()

        return self._finish_ecomain_options()

    async def _show_options_menu(
        self, errors: dict[str, str] | None = None
    ) -> FlowResult:
        actions = self._extra_creation_actions()
        actions.append("measurement_types")
        if (
            self._entry.data.get(CONST_ADD_MODE) != CONST_ADD_MODE_CLOUD
            and (self._firmware_version or 0) >= CONF_ECOMAIN_PHASE_FIRMWARE_VERSION
        ):
            actions.append("channel_configuration")
            if self._solar_options_available:
                actions.extend(("solar_configuration", "solar_calibration"))
        if self._extra_entities:
            actions.append(CONST_EXTRA_ACTION_REMOVE)
        selected_slaves = [
            str(index) for index in self._options.get(CONST_ECOMAIN_SELECTED_SLAVES, [])
        ]
        slave_choices = sorted(
            set(self._available_slaves) | set(selected_slaves), key=int
        )
        schema_fields: dict[Any, Any] = {}
        if slave_choices:
            schema_fields[
                vol.Optional(
                    CONST_ECOMAIN_SELECTED_SLAVES,
                    default=selected_slaves,
                )
            ] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=slave_choices,
                    multiple=True,
                    translation_key=CONST_ECOMAIN_SELECTED_SLAVES,
                    mode=SelectSelectorMode.LIST,
                )
            )
        if self._entry.data.get(CONST_ADD_MODE) != CONST_ADD_MODE_CLOUD:
            schema_fields.update(
                modbus_polling_fields(
                    self._options.get(
                        CONST_LOCAL_UPDATE_INTERVAL, CONF_LOCAL_UPDATE_INTERVAL
                    )
                )
            )
        schema_fields[
            vol.Required(CONST_EXTRA_ACTION, default=CONST_EXTRA_ACTION_FINISH)
        ] = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=actions,
                translation_key=CONST_EXTRA_ACTION,
                mode=SelectSelectorMode.LIST,
            )
        )
        return self.async_show_form(
            step_id=self._navigation_root,
            data_schema=vol.Schema(schema_fields),
            description_placeholders={
                CONST_DEVICE_TYPE: {"ecomain": "ecoMain", "ecoplug": "ecoPlug"}.get(
                    self._entry.data.get(CONST_DEVICE_TYPE), ""
                ),
                CONST_ECOMAIN_SERIAL: str(self._entry.data.get(CONST_ECOMAIN_SERIAL)),
                CONST_EXTRA_ENTITIES: str(len(self._extra_entities)),
            },
            errors=errors or {},
        )

    async def _async_refresh_available_slaves(self) -> dict[str, str] | None:
        if self._entry.data.get(CONST_ADD_MODE) == CONST_ADD_MODE_CLOUD:
            return await self._async_refresh_cloud_slaves()
        return await self._async_refresh_local_slaves()
