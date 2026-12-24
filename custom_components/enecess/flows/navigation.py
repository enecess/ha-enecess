"""Navigation and draft handling shared by configuration and options flows."""

from copy import deepcopy
from functools import wraps

from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector
from homeassistant.helpers.selector import SelectSelectorMode
import voluptuous as vol

from ..ecomain.const import CONST_EXTRA_ACTION

FLOW_ACTION = "flow_action"
CANCEL_MENUS = {
    "init",
    "ecomain_auto_options",
    "ecomain_local_options",
    "ecomain_cloud_options",
    "extra_entities",
}
MENU_STEPS = CANCEL_MENUS | {"user"}
SAVE_STEPS = {
    "extra_formula_expression",
    "extra_transform",
    "extra_aggregate",
    "measurement_types",
    "measurement_types_local",
    "channel_configuration",
    "solar_configuration",
    "solar_calibration",
    "ecoplug_select",
}
BRANCH_STEPS = {
    "user",
    "ecomain_mode",
    "ecomain_auto_scan",
    "ecomain_manual",
    "ecomain_cloud_login",
    "ecoplug_cloud_login",
    "ecomain_cloud_master",
    "channel_device",
    "extra_formula_edit",
    "extra_aggregate_kind",
}
STATE_FIELDS = (
    "_device_type",
    "_mode",
    "_discovered",
    "_cloud_token",
    "_cloud_username",
    "_cloud_password",
    "_ecomain_local_config",
    "_ecomain_cloud_config",
    "_ecoplug_devices",
    "_entry_data",
    "_measurement_types",
    "_solar_measurement_types",
    "_options",
    "_extra_entities",
    "_firmware_version",
    "_firmware_target",
    "_available_slaves",
    "_channel_device",
    "_channel_values",
    "_solar_values",
    "_solar_preview",
    "_cloud_slave_map",
    "_formula_edit_key",
    "_formula_draft",
)


def navigable_step(handler):
    """Handle navigation before validation, network requests or state changes."""

    @wraps(handler)
    async def wrapped(self, user_input=None):
        if getattr(self, "_navigation_depth", 0):
            return await handler(self, user_input)
        self._navigation_init()
        self._navigation_depth = 1
        try:
            step = handler.__name__.removeprefix("async_step_")
            rollback = None
            if user_input is not None:
                values = {
                    key: value
                    for key, value in user_input.items()
                    if key != FLOW_ACTION
                }
                action = user_input.get(FLOW_ACTION, "continue")
                if step in CANCEL_MENUS and values.get(CONST_EXTRA_ACTION) in (
                    "back",
                    "cancel",
                ):
                    action = values.pop(CONST_EXTRA_ACTION)
                if action in ("back", "cancel"):
                    if step in ("extra_remove", "solar_calibration"):
                        # Never replay a removal choice or a request to clear the start time.
                        self._navigation_inputs.pop(step, None)
                    else:
                        self._navigation_inputs[step] = {
                            **self._navigation_inputs.get(step, {}),
                            **deepcopy(values),
                        }
                    return await self._async_navigate(action)
                self._navigation_inputs[step] = deepcopy(values)
                form = self._navigation_forms.get(step)
                if form is not None and self._navigation_history[-1:] == [step]:
                    try:
                        values = form["data_schema"](values)
                    except vol.Invalid as error:
                        field = str(error.path[0]) if error.path else "base"
                        return self.async_show_form(
                            **{**form, "errors": {field: "invalid_input"}}
                        )
                    if step == "solar_calibration" and action == "run_calibration":
                        # A run belongs to this submission, never to a restored draft.
                        values[FLOW_ACTION] = action
                previous_choice = self._navigation_choices.get(step)
                if (
                    step in BRANCH_STEPS
                    and previous_choice is not None
                    and values != previous_choice
                ):
                    rollback = (
                        self._navigation_snapshot(),
                        {
                            name: dict(getattr(self, name))
                            for name in (
                                "_navigation_forms",
                                "_navigation_states",
                                "_navigation_inputs",
                                "_navigation_choices",
                            )
                        },
                    )
                    self._discard_forward_drafts()
                    if self._navigation_root == "user" and step in {
                        "user",
                        "ecomain_mode",
                        "ecomain_auto_scan",
                        "ecomain_manual",
                        "ecomain_cloud_login",
                        "ecoplug_cloud_login",
                        "ecomain_cloud_master",
                    }:
                        self._entry_data = {}
                        self._extra_entities = []
                        self._measurement_types = None
                        self._solar_measurement_types = None
                if step in BRANCH_STEPS:
                    self._navigation_choices[step] = deepcopy(values)
                user_input = values
            result = await handler(self, user_input)
            if (
                rollback is not None
                and result.get("step_id") == step
                and result.get("errors")
            ):
                # A rejected change must not erase completed work from the old branch.
                current_form = self._navigation_forms.get(step)
                self._navigation_restore(rollback[0])
                for name, saved in rollback[1].items():
                    setattr(self, name, saved)
                if current_form is not None:
                    self._navigation_forms[step] = current_form
            return result
        finally:
            self._navigation_depth = 0

    return wrapped


class FlowNavigationMixin:
    """Keep only wizard data in snapshots; never copy clients or HA objects."""

    _navigation_root = "user"

    def _navigation_init(self):
        if not hasattr(self, "_navigation_history"):
            self._navigation_history = []
            self._navigation_forms = {}
            self._navigation_states = {}
            self._navigation_inputs = {}
            self._navigation_choices = {}

    def _navigation_snapshot(self):
        return {
            name: deepcopy(self.__dict__[name])
            for name in STATE_FIELDS
            if name in self.__dict__
        }

    def _navigation_restore(self, state, *, preserve_completed=False):
        retained = {}
        if preserve_completed:
            retained = {
                name: deepcopy(self.__dict__[name])
                for name in (
                    "_entry_data",
                    "_options",
                    "_extra_entities",
                    "_measurement_types",
                    "_solar_measurement_types",
                    "_channel_device",
                    "_channel_values",
                    "_solar_values",
                    "_formula_draft",
                    "_formula_edit_key",
                )
                if name in self.__dict__
            }
        for name in STATE_FIELDS:
            if name in state:
                setattr(self, name, deepcopy(state[name]))
            elif name in self.__dict__:
                delattr(self, name)
        for name, value in retained.items():
            setattr(self, name, value)

    def _discard_forward_drafts(self):
        active = set(self._navigation_history)
        for step in list(self._navigation_forms):
            if step not in active:
                self._navigation_forms.pop(step, None)
                self._navigation_states.pop(step, None)
                self._navigation_inputs.pop(step, None)
                self._navigation_choices.pop(step, None)

    def async_show_form(self, **kwargs):
        """Save the current step and render its navigation controls."""
        self._navigation_init()
        step = kwargs["step_id"]
        if step in self._navigation_history:
            index = self._navigation_history.index(step)
            self._navigation_history = self._navigation_history[: index + 1]
        else:
            self._navigation_history.append(step)
        if step in MENU_STEPS:
            self._discard_forward_drafts()
            self._navigation_inputs.pop(step, None)
        self._navigation_forms[step] = dict(kwargs)
        self._navigation_states[step] = self._navigation_snapshot()
        return self._render_navigation_form(kwargs)

    def _render_navigation_form(self, form):
        step = form["step_id"]
        if hasattr(self, "context"):
            self.context.pop("confirm_only", None)
        if step == "ecomain_local_confirm" and hasattr(
            self, "_navigation_discovery_state"
        ):
            return super().async_show_form(**form)
        values = self._navigation_inputs.get(step, {})
        fields = self._navigation_fields(
            form["data_schema"],
            values,
            step=step,
        )
        if step == "user":
            return super().async_show_form(
                **{**form, "data_schema": vol.Schema(fields)}
            )
        action = "save" if step in SAVE_STEPS else "continue"
        if step in ("ecoplug_select", "ecomain_auto_scan") and not fields:
            action = "retry"
        elif step == "solar_calibration_result":
            action = "use_result"
        actions = [action]
        if step == "solar_calibration":
            actions.append("run_calibration")
        if (
            len(self._navigation_history) > 1
            and step != self._navigation_root
            and not (self._navigation_root == "init" and step == "ecoplug_select")
        ):
            actions.append("back")
        actions.append("cancel")
        if step in CANCEL_MENUS:
            for key, validator in fields.items():
                if str(key) == CONST_EXTRA_ACTION:
                    fields[key] = selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            **{
                                **validator.config,
                                "options": [*validator.config["options"], *actions[1:]],
                            }
                        )
                    )
                    return super().async_show_form(
                        **{**form, "data_schema": vol.Schema(fields)}
                    )
        fields[vol.Required(FLOW_ACTION, default=action)] = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=actions,
                translation_key=FLOW_ACTION,
                mode=SelectSelectorMode.LIST,
            )
        )
        return super().async_show_form(**{**form, "data_schema": vol.Schema(fields)})

    def _navigation_fields(self, schema, values, *, step):
        """Render valid defaults and let incomplete drafts use navigation."""
        fields = {}
        for key, validator in schema.schema.items():
            name = str(key)
            default = vol.UNDEFINED
            if isinstance(key, vol.Marker) and key.default is not vol.UNDEFINED:
                default = key.default()
            # Replaying a draft must not make an initially empty dropdown required.
            preselected = default is not vol.UNDEFINED and bool(default)
            candidate = values.get(name, default)
            if isinstance(validator, section):
                validator = section(
                    vol.Schema(
                        self._navigation_fields(
                            validator.schema,
                            candidate if isinstance(candidate, dict) else {},
                            step=step,
                        )
                    ),
                    validator.options,
                )
                default = {
                    str(key): key.default()
                    for key in validator.schema.schema
                    if key.default is not vol.UNDEFINED
                }
            elif candidate is not vol.UNDEFINED:
                try:
                    default = vol.Schema(validator)(candidate)
                except vol.Invalid:
                    default = vol.UNDEFINED
            # The saved editor schema still requires every choice on Save.
            required = isinstance(key, vol.Required) and (
                step == "user"
                or (step == "channel_configuration" and default is not vol.UNDEFINED)
                or (
                    preselected
                    and default is not vol.UNDEFINED
                    and isinstance(validator, selector.SelectSelector)
                    and validator.config.get("mode") == SelectSelectorMode.DROPDOWN
                    and not validator.config.get("multiple")
                )
            )
            marker = vol.Required if required else vol.Optional
            description = getattr(key, "description", None)
            if step == "solar_calibration" and name == "since" and values:
                # Back and validation errors must leave the start time clearable.
                description = (
                    {"suggested_value": default}
                    if default is not vol.UNDEFINED
                    else None
                )
                default = vol.UNDEFINED
            fields[marker(name, default=default, description=description)] = validator
        return fields

    async def _async_navigate(self, action):
        history = self._navigation_history
        if action == "back" and len(history) > 1:
            target_index = len(history) - 2
        elif action == "cancel":
            target_index = next(
                (
                    index
                    for index in range(len(history) - 2, -1, -1)
                    if history[index] in CANCEL_MENUS
                ),
                None,
            )
        else:
            target_index = None
        if target_index is None:
            if action == "back" and history:
                return self._render_navigation_form(self._navigation_forms[history[-1]])
            self._reset_navigation_drafts()
            if hasattr(self, "_navigation_discovery_state"):
                # Keep the pending discovery flow and its device identity alive.
                self._navigation_restore(self._navigation_discovery_state)
                return await self.async_step_ecomain_local_confirm()
            return self.async_abort(reason="user_cancelled")
        target = history[target_index]
        state = self._navigation_states[target]
        if action == "back" and target in {
            "ecomain_local_confirm",
            "ecomain_local_setup",
        }:
            # These steps share the same local device and its validated draft.
            state = {**state, "_ecomain_local_config": self._ecomain_local_config}
        self._navigation_restore(state, preserve_completed=action == "back")
        self._navigation_history = history[: target_index + 1]
        if action == "cancel" or target == "solar_calibration":
            self._discard_forward_drafts()
        if target == "solar_calibration":
            # Auto may have refreshed while the preview was open.
            return await self.async_step_solar_calibration()
        return self._render_navigation_form(
            {**self._navigation_forms[target], "errors": {}}
        )

    def _reset_navigation_drafts(self):
        self._navigation_history.clear()
        self._navigation_forms.clear()
        self._navigation_states.clear()
        self._navigation_inputs.clear()
        self._navigation_choices.clear()
        if self._navigation_root == "user":
            self._navigation_restore(self._navigation_initial_state)
        if hasattr(self, "_reset_formula"):
            self._reset_formula()
