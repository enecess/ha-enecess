"""Edit ecoSolarMonitor calibration limits without changing the running entry."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal

from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util
import voluptuous as vol

from ...const import (
    CONST_ADD_MODE,
    CONST_ADD_MODE_CLOUD,
    CONST_DEVICE_ECOMAIN,
    CONST_DEVICE_TYPE,
)
from ...ecomain.const import (
    CONF_ECOMAIN_SOLAR_DEVICE_INDEX,
    CONF_ECOMAIN_SOLAR_FIRMWARE_VERSION,
    CONST_ECOMAIN_FIRMWARE_VERSION,
    CONST_SOLAR_CALIBRATION,
)
from ...ecomain.selection import eligible_calibration, get_entry_slaves
from ...ecomain.solar import history
from ...ecomain.solar.model import (
    CalibrationOptions,
    CalibrationResult,
    calibration_options,
)
from ..navigation import navigable_step
from .calibration_display import _active_status, _async_labels, _duration, _local_time

if TYPE_CHECKING:
    from ...runtime import EnecessConfigEntry


def _comparison(
    entry: EnecessConfigEntry, draft: CalibrationOptions
) -> tuple[CalibrationResult | None, Literal["selected", "current", "previous"]]:
    """Choose the baseline that saving Manual would keep at this instant."""
    runtime = getattr(entry, "runtime_data", None)
    solar = getattr(runtime, "solar", None)
    active = solar.active_result if solar is not None else None
    if draft.mode == "manual" and draft.manual_result is not None:
        if (
            active == draft.manual_result
            and calibration_options(entry.options).mode == "manual"
        ):
            return active, "current"
        return draft.manual_result, "selected"
    if active is not None:
        return active, "current"
    return calibration_options(entry.options).manual_result, "previous"


def _edited_options(
    entry: EnecessConfigEntry, saved: CalibrationOptions, user_input
) -> CalibrationOptions:
    """Apply validated controls without changing the committed manual record."""
    mode = user_input["mode"]
    period, since = saved.scope
    if mode in ("auto", "manual"):
        period = user_input.get("period", period)
        value = user_input.get("since")
        if not value:
            since = None
        elif not user_input["clear_since"]:
            stamp = datetime.fromisoformat(value) if isinstance(value, str) else value
            # Keep the exact hardware timestamp behind an unchanged suggestion.
            if since is None or stamp != dt_util.as_local(since).replace(
                tzinfo=None, microsecond=0
            ):
                since = dt_util.as_utc(stamp)

    if mode == "manual":
        result, source = _comparison(entry, saved)
        warning = saved.needs_recalibration and not (
            source == "current" and calibration_options(entry.options).mode == "auto"
        )
    else:
        # A selection discarded before Finish must never replace the stored result.
        committed = calibration_options(entry.options)
        result = committed.manual_result
        warning = committed.needs_recalibration
    return CalibrationOptions(
        mode=mode,
        period=period,
        since=None if user_input["clear_since"] else since,
        manual_result=result,
        needs_recalibration=warning,
    )


class SolarCalibrationFlowMixin:
    """Keep calibration edits in the options draft until Finish."""

    @property
    def _solar_options_available(self) -> bool:
        return (
            self._entry.data.get(CONST_DEVICE_TYPE) == CONST_DEVICE_ECOMAIN
            and self._entry.data.get(CONST_ADD_MODE) != CONST_ADD_MODE_CLOUD
            and (self._measurement_entry_data.get(CONST_ECOMAIN_FIRMWARE_VERSION) or 0)
            >= CONF_ECOMAIN_SOLAR_FIRMWARE_VERSION
            and CONF_ECOMAIN_SOLAR_DEVICE_INDEX
            in get_entry_slaves(self._entry.data, self._options)
        )

    @navigable_step
    async def async_step_solar_calibration(self, user_input=None) -> FlowResult:
        """Validate the sources and store only durable HA preferences."""
        if not self._solar_options_available:
            return self.async_abort(reason="solar_unavailable")

        saved = calibration_options(self._options)
        policy = history.recorder_retention(self.hass)
        suggested = _local_time(saved.since) if saved.since else None
        errors = {}
        if user_input is not None:
            mode = user_input["mode"]
            proposed = {**self._options, CONST_SOLAR_CALIBRATION: {"mode": mode}}
            if (
                eligible_calibration(self._measurement_entry_data, proposed).mode
                != mode
            ):
                errors["base"] = "solar_sources_required"
            elif mode == "auto" and policy is None and saved.mode != "auto":
                errors["base"] = "solar_recorder_required"
            else:
                draft = _edited_options(self._entry, saved, user_input)
                self._options[CONST_SOLAR_CALIBRATION] = draft.as_dict()
                return await self._show_options_menu()

            # An error must not convert a suggested time to a schema default.
            suggested = self._navigation_inputs[CONST_SOLAR_CALIBRATION].pop(
                "since", None
            )

        labels = await _async_labels(
            self.hass, self.context.get("language") or self.hass.config.language
        )
        fields = {
            vol.Required("mode", default=saved.mode): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=["off", "direct", "auto", "manual"],
                    translation_key="solar_calibration_mode",
                    mode=selector.SelectSelectorMode.LIST,
                )
            )
        }
        history_hint = ""
        if policy is not None:
            choices = history.period_choices(policy.days)
            system = labels["system" if policy.auto_purge else "no_purge"]
            period = saved.period or policy.default_period
            if period in dict(choices):
                period_field = vol.Required("period", default=period)
            else:
                # A blank selection retains the saved fixed window. Choosing the
                # system limit explicitly switches to following Recorder.
                period_field = vol.Optional("period")
                fixed_days = int(period)
                history_hint = labels[
                    "fixed_equal" if fixed_days == policy.days else "fixed"
                ].format(
                    saved=_duration(labels, fixed_days),
                    effective=_duration(labels, policy.days),
                )
            fields[period_field] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {
                            "value": value,
                            "label": system.format(duration=_duration(labels, days))
                            if value == "system"
                            else _duration(labels, days),
                        }
                        for value, days in choices
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )

        fields[
            vol.Optional(
                "since",
                description={"suggested_value": suggested} if suggested else None,
            )
        ] = selector.DateTimeSelector()
        fields[vol.Optional("clear_since", default=False)] = selector.BooleanSelector()
        return self.async_show_form(
            step_id=CONST_SOLAR_CALIBRATION,
            data_schema=vol.Schema(fields),
            description_placeholders={
                "status": _active_status(
                    self._entry,
                    labels,
                    recorder_available=policy is not None,
                    recorder_error=errors.get("base") == "solar_recorder_required",
                ),
                "history": history_hint,
            },
            errors=errors,
        )
