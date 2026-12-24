"""Format ecoSolarMonitor calibration history and power examples for native forms."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal

from homeassistant.helpers.http import current_request
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from ...const import DOMAIN
from ...ecomain.solar.calibration import baseline_dropped, baseline_examples
from ...ecomain.solar.model import CalibrationResult, calibration_options

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ...runtime import EnecessConfigEntry


_LANGUAGES = ("en", "zh-Hans", "de", "fr", "it", "pl")


async def _async_labels(hass: HomeAssistant, language: str | None) -> dict[str, str]:
    """Use the viewer's language for dynamic text and whole-watt grouping."""
    # Native options requests do not include the viewer's language in flow context.
    if not language and (request := current_request.get()) is not None:
        from homeassistant.components.http.const import KEY_HASS_USER  # noqa: PLC0415
        from homeassistant.util.language import matches  # noqa: PLC0415

        user = request.get(KEY_HASS_USER)
        if user is not None and "frontend" in hass.config.components:
            from homeassistant.components.frontend.storage import (  # noqa: PLC0415
                async_user_store,
            )

            store = await async_user_store(hass, user.id)
            profile = store.data.get("language")
            if isinstance(profile, dict) and profile.get("language") in _LANGUAGES:
                language = profile["language"]
        if not language:
            browser = request.headers.get("Accept-Language", "").partition(",")[0]
            preferred = browser.partition(";")[0].strip()
            if preferred and preferred != "*":
                language = next(iter(matches(preferred, _LANGUAGES)), None)

    language = language or hass.config.language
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


def comparison_text(
    candidate: CalibrationResult,
    previous: CalibrationResult | None,
    source: Literal["selected", "current", "previous"],
    comparison_error_w: float | None,
    labels: dict[str, str],
) -> str:
    """Compare both baselines at the new reference using this run's errors."""

    def row(key: str, watts: float) -> str:
        return f"{labels[key]} · {_watts(labels, watts)} W"

    parts = [
        labels["coverage"].format(
            duration=_duration(labels, candidate.effective_days),
            valid=candidate.valid_days,
        ),
        labels["comparison" if previous else "examples"],
    ]
    for estimated, baseline, old in baseline_examples(
        candidate.line, candidate.reference_w, previous.line if previous else None
    ):
        rows = [labels["estimated_at"].format(estimated=_watts(labels, estimated))]
        if old is not None:
            rows.append(row(f"{source}_baseline", old))
        rows.append(row("candidate_baseline", baseline))
        if old is not None:
            change = baseline - old
            sign = "−" if change < 0 else "+" if change > 0 else ""
            rows.append(f"{labels['change']} · {sign}{_watts(labels, abs(change))} W")
        parts.append("  \n".join(rows))

    errors = [labels["comparison_error"]]
    if comparison_error_w is not None:
        errors.append(row(f"{source}_calibration", comparison_error_w))
    errors.append(row("candidate_calibration", candidate.error_w))
    parts.append("  \n".join(errors))
    if previous and baseline_dropped(
        candidate.line, previous.line, candidate.reference_w
    ):
        parts.append(labels["drop_warning"])
    return "\n\n".join(parts)


def _active_status(
    entry: EnecessConfigEntry,
    labels: dict[str, str],
    *,
    recorder_available: bool,
    recorder_error: bool = False,
    insufficient_history_error: bool = False,
) -> str:
    """Describe the running configuration independently of the pending draft."""
    current = calibration_options(entry.options)
    mode = current.mode
    if mode in ("off", "direct"):
        return labels[mode]

    runtime = getattr(entry, "runtime_data", None)
    solar = getattr(runtime, "solar", None)
    if solar is None:
        status = "unavailable"
        if mode == "manual" and current.manual_result is None:
            status = "pending"
        result = reason = None
    else:
        status, reason, result = solar.status, solar.reason, solar.active_result

    if (
        reason == "history_unavailable" and (not recorder_available or recorder_error)
    ) or (reason == "insufficient_history" and insufficient_history_error):
        reason = None
    if result is None and reason and reason != "insufficient_history":
        status = reason
    missing_history = mode == "auto" and not recorder_available
    if missing_history and status == "unavailable":
        status = None if recorder_error else "no_recorder"
    parts = [f"{labels[mode]} · {labels[status]}" if status else labels[mode]]
    if solar is None:
        return parts[0]

    if result is not None and reason:
        parts.append(labels[reason])
    if mode == "manual" and result is not None and current.needs_recalibration:
        parts.append(labels["needs_recalibration"])
    if missing_history and not recorder_error and status != "no_recorder":
        parts.append(labels["no_recorder"])
    coverage = result or solar
    if coverage.effective_days is not None and coverage.valid_days is not None:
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
