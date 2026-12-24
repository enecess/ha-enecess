"""Format ecoSolarMonitor calibration history and power examples for native forms."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from ...const import DOMAIN
from ...ecomain.solar.calibration import baseline_examples
from ...ecomain.solar.model import calibration_options

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ...runtime import EnecessConfigEntry


async def _async_labels(hass: HomeAssistant, language: str) -> dict[str, str]:
    """Use the viewer's language for dynamic text and whole-watt grouping."""
    translations = await async_get_translations(hass, language, "common", {DOMAIN})
    prefix = f"component.{DOMAIN}.common.solar_"
    labels = {
        key.removeprefix(prefix): value
        for key, value in translations.items()
        if key.startswith(prefix)
    }
    labels["separator"] = {"de": ".", "it": ".", "fr": "\u202f", "pl": "\xa0"}.get(
        language.partition("-")[0], ","
    )
    return labels


def _watts(labels: dict[str, str], value: float) -> str:
    """Group whole watts without changing the underlying measurement."""
    return f"{round(value):,}".replace(",", labels["separator"])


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
    current = calibration_options(entry.options)
    mode = current.mode
    if mode in ("off", "direct"):
        return labels[mode]

    runtime = getattr(entry, "runtime_data", None)
    solar = getattr(runtime, "solar", None)
    show_hint = mode == "auto" and not recorder_available and not recorder_error
    if solar is None:
        status = "no_recorder" if show_hint else "unavailable"
        if mode == "manual" and current.manual_result is None:
            status = "pending"
        return f"{labels[mode]} · {labels[status]}"

    result = solar.active_result
    parts = [labels[solar.status]]
    reason = solar.reason
    if reason and (recorder_available or reason != "history_unavailable"):
        # A frozen result needs both its status and the reason it is still in use.
        if result is not None:
            parts.append(labels[reason])
        elif reason != "insufficient_history":
            parts[0] = labels[reason]
    parts[0] = f"{labels[mode]} · {parts[0]}"
    if show_hint:
        parts.append(labels["no_recorder"])
    coverage = result or solar
    if coverage.effective_days is not None:
        parts.append(
            labels["coverage"].format(
                duration=_duration(labels, coverage.effective_days),
                valid=coverage.valid_days,
            )
        )
    if result is not None:
        parts.append(labels["updated"].format(time=_local_time(result.updated_at)))
        parts.append(labels["examples"])
        parts.extend(
            labels["example"].format(
                estimated=_watts(labels, estimated), baseline=_watts(labels, baseline)
            )
            for estimated, baseline, _ in baseline_examples(
                result.line, result.reference_w
            )
        )
        parts.append(
            labels["typical_error"].format(error=_watts(labels, result.error_w))
        )
    return "\n\n".join(parts)
