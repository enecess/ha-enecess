"""Configure ecoMain derived entities in the setup and options flows."""

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.selector import SelectSelectorMode
import voluptuous as vol

from ...ecomain.const import (
    CONST_EXTRA_ACTION_ADD_AGGREGATE,
    CONST_EXTRA_ACTION_ADD_TRANSFORM,
    CONST_EXTRA_ACTION_FINISH,
    CONST_EXTRA_ENTITIES,
    CONST_EXTRA_ENTITY_NAME,
    CONST_EXTRA_ENTITY_OPERATION,
    CONST_EXTRA_ENTITY_REMOVE,
    CONST_EXTRA_ENTITY_SOURCE,
    CONST_EXTRA_ENTITY_SOURCE_KIND,
    CONST_EXTRA_ENTITY_SOURCES,
)
from ...ecomain.extras.model import (
    EXTRA_AGGREGATE_OPERATIONS,
    EXTRA_SOURCE_KINDS,
    EXTRA_TRANSFORM_OPERATIONS,
    normalize_extra_entity,
)
from ...ecomain.selection import build_entry_descriptions
from ..navigation import navigable_step
from .menu import id_dropdown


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


def _extra_entity_errors(
    user_input: dict[str, Any], *, aggregate: bool = False
) -> dict[str, str]:
    """Validate names and aggregate source counts before saving an extra entity."""
    errors = {}
    if not user_input.get(CONST_EXTRA_ENTITY_NAME, "").strip():
        errors[CONST_EXTRA_ENTITY_NAME] = "extra_name_required"
    if aggregate and len(user_input.get(CONST_EXTRA_ENTITY_SOURCES) or []) < 2:
        errors[CONST_EXTRA_ENTITY_SOURCES] = "aggregate_sources_required"
    return errors


def _extra_source_counts(
    entry_data: dict[str, Any], options: dict[str, Any]
) -> dict[str, int]:
    """Count usable sources for each supported transform/aggregate kind."""
    return {
        kind: len(build_source_options(entry_data, options, source_kind=kind))
        for kind in EXTRA_SOURCE_KINDS
    }


class ExtraEntityFlowMixin:
    """Edit the host's extra entity draft and return to its menu on Save."""

    def _extra_creation_actions(self) -> list[str]:
        """Offer creation actions only when their minimum inputs are available."""
        counts = _extra_source_counts(*self._formula_context)
        actions = [CONST_EXTRA_ACTION_FINISH]
        if counts["power"]:
            actions.append(CONST_EXTRA_ACTION_ADD_TRANSFORM)
        if any(count >= 2 for count in counts.values()):
            actions.append(CONST_EXTRA_ACTION_ADD_AGGREGATE)
        if self._formula_result_types():
            actions.append("add_formula")
        if any(extra.get("operation") == "formula" for extra in self._extra_entities):
            actions.append("edit_formula")
        return actions

    @property
    def _extra_form_details(self) -> dict[str, dict[str, str]]:
        if self._is_options_flow:
            return {}
        return {
            "description_placeholders": {
                CONST_EXTRA_ENTITIES: str(len(self._extra_entities))
            }
        }

    async def _async_add_extra(self, user_input: dict[str, Any]) -> FlowResult:
        self._extra_entities.append(
            normalize_extra_entity(user_input, self._extra_entities)
        )
        return await self._async_extras_done()

    @navigable_step
    async def async_step_extra_transform(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Configure a derived entity using a selected power source."""
        errors = {}
        if user_input is not None:
            errors = _extra_entity_errors(user_input)
            if not errors:
                return await self._async_add_extra(user_input)
        source_options = build_source_options(
            *self._formula_context, source_kind="power", power_only=True
        )
        return self.async_show_form(
            step_id="extra_transform",
            data_schema=vol.Schema(
                {
                    vol.Required(CONST_EXTRA_ENTITY_NAME): str,
                    vol.Required(CONST_EXTRA_ENTITY_OPERATION): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=EXTRA_TRANSFORM_OPERATIONS,
                            translation_key=CONST_EXTRA_ENTITY_OPERATION,
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                    vol.Required(CONST_EXTRA_ENTITY_SOURCE): id_dropdown(
                        source_options
                    ),
                }
            ),
            errors=errors or ({} if source_options else {"base": "no_source_entities"}),
            **self._extra_form_details,
        )

    @navigable_step
    async def async_step_extra_aggregate_kind(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose the measurement kind for an aggregate entity."""
        if user_input is not None:
            return await self.async_step_extra_aggregate(user_input)
        kinds = [
            kind
            for kind, count in _extra_source_counts(*self._formula_context).items()
            if count >= 2
        ]
        return self.async_show_form(
            step_id="extra_aggregate_kind",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONST_EXTRA_ENTITY_SOURCE_KIND
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=kinds,
                            translation_key=CONST_EXTRA_ENTITY_SOURCE_KIND,
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                }
            ),
            errors={},
            **self._extra_form_details,
        )

    @navigable_step
    async def async_step_extra_aggregate(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Validate and add an aggregate of selected source entities."""
        errors = {}
        if user_input is not None and CONST_EXTRA_ENTITY_OPERATION in user_input:
            errors = _extra_entity_errors(user_input, aggregate=True)
            if not errors:
                return await self._async_add_extra(user_input)
        source_kind = (user_input or {}).get(CONST_EXTRA_ENTITY_SOURCE_KIND, "power")
        source_options = build_source_options(
            *self._formula_context, source_kind=source_kind
        )
        return self.async_show_form(
            step_id="extra_aggregate",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONST_EXTRA_ENTITY_SOURCE_KIND, default=source_kind
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[source_kind],
                            translation_key=CONST_EXTRA_ENTITY_SOURCE_KIND,
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                    vol.Required(CONST_EXTRA_ENTITY_NAME): str,
                    vol.Required(CONST_EXTRA_ENTITY_OPERATION): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=EXTRA_AGGREGATE_OPERATIONS,
                            translation_key=CONST_EXTRA_ENTITY_OPERATION,
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                    vol.Required(CONST_EXTRA_ENTITY_SOURCES): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {"value": key, "label": label}
                                for key, label in source_options.items()
                            ],
                            multiple=True,
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                }
            ),
            errors=errors or ({} if source_options else {"base": "no_source_entities"}),
            **self._extra_form_details,
        )

    @navigable_step
    async def async_step_extra_remove(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Remove a selected extra entity from the configuration draft."""
        if user_input is not None:
            remove_key = user_input[CONST_EXTRA_ENTITY_REMOVE]
            self._extra_entities = [
                extra
                for extra in self._extra_entities
                if extra.get("key") != remove_key
            ]
            return await self._async_extras_done()
        options = {
            extra["key"]: extra.get("name") or extra["key"]
            for extra in self._extra_entities
        }
        return self.async_show_form(
            step_id="extra_remove",
            data_schema=vol.Schema(
                {
                    vol.Required(CONST_EXTRA_ENTITY_REMOVE): id_dropdown(options),
                }
            ),
            errors={} if options else {"base": "no_extra_entities"},
            **self._extra_form_details,
        )
