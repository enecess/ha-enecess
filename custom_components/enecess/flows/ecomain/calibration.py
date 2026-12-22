"""Edit ecoSolarMonitor calibration limits without changing the running entry."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util
import voluptuous as vol

from ...const import (
    CONST_ADD_MODE,
    CONST_ADD_MODE_CLOUD,
    CONST_DEVICE_ECOMAIN,
    CONST_DEVICE_TYPE,
    DOMAIN,
)
from ...ecomain.const import (
    CONF_ECOMAIN_SOLAR_DEVICE_INDEX,
    CONF_ECOMAIN_SOLAR_FIRMWARE_VERSION,
    CONST_ECOMAIN_FIRMWARE_VERSION,
    CONST_SOLAR_CALIBRATION,
)
from ...ecomain.selection import eligible_calibration, get_entry_slaves
from ...ecomain.solar import history
from ...ecomain.solar.model import calibration_options
from ..navigation import navigable_step

if TYPE_CHECKING:
    from ...runtime import EnecessConfigEntry


def _local_time(stamp: datetime) -> str:
    """Use the local wall time expected by the native date/time control."""
    return dt_util.as_local(stamp).strftime("%Y-%m-%d %H:%M:%S")


def _duration(labels: dict[str, str], days: int) -> str:
    return labels["day" if days == 1 else "days"].format(days=days)


def _active_status(
    entry: EnecessConfigEntry,
    labels: dict[str, str],
    *,
    recorder_available: bool,
    recorder_error: bool = False,
) -> str:
    """Describe the running configuration independently of the pending draft."""
    runtime = getattr(entry, "runtime_data", None)
    solar = getattr(runtime, "solar", None)
    show_recorder_hint = not recorder_available and not recorder_error
    if solar is None:
        mode = calibration_options(entry.options).mode
        if mode != "auto":
            return labels[mode]
        return labels["no_recorder" if show_recorder_hint else "unavailable"]

    parts = [labels[solar.status]]
    reason = solar.reason
    if reason and (recorder_available or reason != "history_unavailable"):
        # A frozen result needs both its status and the reason it is still in use.
        # Without a result the reason alone describes the current state.
        if solar.line is not None:
            parts.append(labels[reason])
        elif reason != "insufficient_history":
            parts[0] = labels[reason]
    if show_recorder_hint:
        parts.append(labels["no_recorder"])
    if solar.effective_days is not None:
        parts.append(
            labels["coverage"].format(
                duration=_duration(labels, solar.effective_days), valid=solar.valid_days
            )
        )
    if solar.line is not None:
        if solar.updated_at is not None:
            parts.append(labels["updated"].format(time=_local_time(solar.updated_at)))
        parts.append(labels["slope"].format(slope=f"{solar.line.slope:.6g}"))
        parts.append(labels["offset"].format(offset=f"{solar.line.offset_w:.6g}"))
    return "\n\n".join(parts)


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
            draft = {"mode": mode}
            proposed = {**self._options, CONST_SOLAR_CALIBRATION: draft}
            if (
                eligible_calibration(self._measurement_entry_data, proposed).mode
                != mode
            ):
                errors["base"] = "solar_sources_required"
            elif mode == "auto" and policy is None and saved.mode != "auto":
                errors["base"] = "solar_recorder_required"
            else:
                period, value = saved.period, suggested
                if mode == "auto":
                    period = user_input.get("period", period)
                    value = user_input.get("since")
                if period:
                    draft["period"] = period
                if value and not user_input["clear_since"]:
                    # Keep the exact hardware time behind an unchanged suggestion.
                    if saved.since and value == suggested:
                        since = saved.since
                    else:
                        since = dt_util.as_utc(
                            datetime.fromisoformat(value)
                            if isinstance(value, str)
                            else value
                        )
                    draft["since"] = since.isoformat()
                self._options[CONST_SOLAR_CALIBRATION] = draft
                return await self._show_options_menu()

            # An error must not convert a suggested time to a schema default.
            suggested = self._navigation_inputs[CONST_SOLAR_CALIBRATION].pop(
                "since", None
            )

        translations = await async_get_translations(
            self.hass,
            self.context.get("language") or self.hass.config.language,
            "common",
            {DOMAIN},
        )
        prefix = f"component.{DOMAIN}.common.solar_"
        labels = {
            key.removeprefix(prefix): value
            for key, value in translations.items()
            if key.startswith(prefix)
        }
        fields = {
            vol.Required("mode", default=saved.mode): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=["off", "direct", "auto"],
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
