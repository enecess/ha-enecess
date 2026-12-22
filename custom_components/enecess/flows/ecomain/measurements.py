"""Choose meter and solar measurements in the setup and options flows."""

from typing import Any

from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.selector import SelectSelectorMode
from homeassistant.helpers.translation import async_get_translations
import voluptuous as vol

from ...const import CONST_ADD_MODE, CONST_ADD_MODE_CLOUD, DOMAIN
from ...ecomain.const import (
    CONF_ECOMAIN_EXTENDED_FIRMWARE_VERSION,
    CONF_ECOMAIN_SOLAR_DEVICE_INDEX,
    CONF_ECOMAIN_SOLAR_FIRMWARE_VERSION,
    CONST_ECOMAIN_FIRMWARE_VERSION,
    CONST_MEASUREMENT_TYPES,
    CONST_SOLAR_MEASUREMENT_TYPES,
)
from ...ecomain.extras.model import selection_removes_extra_sources
from ...ecomain.meter.model import CLOUD_MEASUREMENTS, LOCAL_MEASUREMENTS
from ...ecomain.selection import (
    available_local_measurements,
    eligible_calibration,
    get_entry_measurement_types,
    get_entry_slaves,
    get_entry_solar_measurement_types,
)
from ...ecomain.solar.model import SOLAR_MEASUREMENTS
from ..navigation import navigable_step


def _measurement_schema(
    entry_data: dict[str, Any],
    selected: list[str],
    *,
    preserve_selected: bool = False,
    entry_options: dict[str, Any] | None = None,
) -> vol.Schema:
    choices = (
        CLOUD_MEASUREMENTS
        if entry_data.get(CONST_ADD_MODE) == CONST_ADD_MODE_CLOUD
        else available_local_measurements(
            entry_data.get(CONST_ECOMAIN_FIRMWARE_VERSION)
        )
    )
    if entry_data.get(CONST_ADD_MODE) != CONST_ADD_MODE_CLOUD:
        # Keep existing choices visible so only an explicit deselection removes them.
        choices = tuple(
            item
            for item in LOCAL_MEASUREMENTS
            if item in choices or (preserve_selected and item in selected)
        )
    fields = {}
    if (
        entry_data.get(CONST_ADD_MODE) != CONST_ADD_MODE_CLOUD
        and (entry_data.get(CONST_ECOMAIN_FIRMWARE_VERSION) or 0)
        >= CONF_ECOMAIN_SOLAR_FIRMWARE_VERSION
        and CONF_ECOMAIN_SOLAR_DEVICE_INDEX
        in get_entry_slaves(entry_data, entry_options)
    ):
        fields[
            vol.Required(
                CONST_SOLAR_MEASUREMENT_TYPES,
                default=get_entry_solar_measurement_types(entry_options),
            )
        ] = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=list(SOLAR_MEASUREMENTS),
                multiple=True,
                translation_key=CONST_SOLAR_MEASUREMENT_TYPES,
                mode=SelectSelectorMode.LIST,
            )
        )
    fields.update(
        {
            vol.Required(
                CONST_MEASUREMENT_TYPES,
                default=[item for item in selected if item in choices],
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(choices),
                    multiple=True,
                    translation_key=CONST_MEASUREMENT_TYPES,
                    mode=SelectSelectorMode.LIST,
                )
            )
        }
    )
    return vol.Schema(fields)


def has_measurements(entry_data: dict[str, Any], options: dict[str, Any]) -> bool:
    """Count configured selections even while firmware or devices are unavailable."""
    return bool(
        set(get_entry_measurement_types(entry_data, options)).intersection(
            CLOUD_MEASUREMENTS
            if entry_data.get(CONST_ADD_MODE) == CONST_ADD_MODE_CLOUD
            else LOCAL_MEASUREMENTS
        )
        or (
            entry_data.get(CONST_ADD_MODE) != CONST_ADD_MODE_CLOUD
            and CONF_ECOMAIN_SOLAR_DEVICE_INDEX in get_entry_slaves(entry_data, options)
            and set(get_entry_solar_measurement_types(options)).intersection(
                SOLAR_MEASUREMENTS
            )
        )
    )


def removes_calibration_sources(entry_data, options, proposed) -> bool:
    """Protect explicit solar selections even during temporary capability loss."""
    current = eligible_calibration(entry_data, options, include_unsupported=True)
    if current.mode == "off":
        return False
    updated = eligible_calibration(entry_data, proposed, include_unsupported=True)
    return updated.mode == "off"


class MeasurementFlowMixin:
    """Validate a proposed selection before updating the host's drafts."""

    @navigable_step
    async def async_step_measurement_types(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Select measurements while retaining sources used by extra entities."""
        entry_data, options = self._formula_context
        selected = options[CONST_MEASUREMENT_TYPES]
        errors = {}
        if user_input is not None:
            selected = user_input[CONST_MEASUREMENT_TYPES]
            proposed = {**options, CONST_MEASUREMENT_TYPES: selected}
            solar = user_input.get(
                CONST_SOLAR_MEASUREMENT_TYPES,
                options.get(CONST_SOLAR_MEASUREMENT_TYPES),
            )
            if solar is not None:
                proposed[CONST_SOLAR_MEASUREMENT_TYPES] = solar
            if removes_calibration_sources(entry_data, options, proposed):
                errors["base"] = "solar_in_use"
            elif not has_measurements(entry_data, proposed):
                errors["base"] = "no_measurements_selected"
            elif selection_removes_extra_sources(entry_data, options, proposed):
                errors["base"] = "measurement_in_use"
            else:
                return await self._async_measurements_done(
                    list(selected), list(solar) if solar is not None else None
                )
        schema = _measurement_schema(
            entry_data,
            selected,
            preserve_selected=self._is_options_flow,
            entry_options=options,
        )
        if entry_data.get(CONST_ADD_MODE) == CONST_ADD_MODE_CLOUD:
            return self.async_show_form(
                step_id="measurement_types", data_schema=schema, errors=errors
            )

        firmware = entry_data.get(CONST_ECOMAIN_FIRMWARE_VERSION)
        hint = ""
        if firmware is not None and firmware < CONF_ECOMAIN_EXTENDED_FIRMWARE_VERSION:
            translations = await async_get_translations(
                self.hass,
                self.context.get("language") or self.hass.config.language,
                "common",
                {DOMAIN},
            )
            hint = (
                "\n\n"
                + translations[f"component.{DOMAIN}.common.firmware_upgrade_hint"]
            )
        return self.async_show_form(
            step_id="measurement_types_local",
            description_placeholders={
                "firmware_version": str(firmware) if firmware is not None else "—",
                "firmware_hint": hint,
            },
            data_schema=schema,
            errors=errors,
        )

    @navigable_step
    async def async_step_measurement_types_local(self, user_input=None):
        """Handle the local measurement form with firmware details."""
        return await self.async_step_measurement_types(user_input)
