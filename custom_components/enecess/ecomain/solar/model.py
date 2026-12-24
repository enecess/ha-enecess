"""Define ecoSolarMonitor measurements, register layout and calibration options."""

from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from math import isfinite
from typing import Literal

from ..const import CONF_ECOMAIN_SOLAR_DEVICE_INDEX, CONST_SOLAR_CALIBRATION
from ..model import RegisterSpec
from .calibration import Calibration, Fit

# Measurement: address, width, scale, signed, kind.
_SOLAR_LAYOUT = {
    "solar_irradiance": (4000, 1, 0.1, True, "irradiance"),
    "solar_tilt_angle": (4004, 1, 0.1, True, "tilt_angle"),
    "solar_module_temperature": (4002, 1, 0.1, True, "temperature"),
    "solar_actual_power": (4008, 2, 0.01, True, "power"),
    "solar_estimated_power": (4006, 2, 0.01, True, "power"),
    "solar_performance_ratio": (4005, 1, 0.1, True, "performance_ratio"),
    "solar_actual_energy": (4014, 4, 0.001, False, "energy"),
    "solar_estimated_energy": (4010, 4, 0.001, False, "energy"),
    "solar_yesterday_performance_ratio": (4018, 1, 0.1, True, "performance_ratio"),
    "solar_yesterday_estimated_energy": (4019, 4, 0.001, False, "energy"),
    "solar_yesterday_actual_energy": (4023, 4, 0.001, False, "energy"),
    "solar_today_performance_ratio": (4027, 1, 0.1, True, "performance_ratio"),
    "solar_today_estimated_energy": (4028, 4, 0.001, False, "energy"),
    "solar_today_actual_energy": (4032, 4, 0.001, False, "energy"),
}
SOLAR_MEASUREMENTS = tuple(_SOLAR_LAYOUT)
DEFAULT_SOLAR_MEASUREMENTS = SOLAR_MEASUREMENTS[:5]

type CalibrationMode = Literal["off", "direct", "auto", "manual"]
type CalibrationPeriod = Literal["3", "7", "14", "system"]


@dataclass(frozen=True)
class CalibrationResult:
    """Keep the fitted line and the history that produced it together."""

    line: Calibration
    updated_at: datetime
    valid_days: int
    period: CalibrationPeriod
    effective_days: int
    since: datetime | None
    reference_w: float
    error_w: float

    def as_dict(self) -> dict[str, str | float | int | None]:
        """Persist the original precision without samples or comparison statistics."""
        return {
            "slope": self.line.slope,
            "offset_w": self.line.offset_w,
            "updated_at": self.updated_at.astimezone(UTC).isoformat(),
            "valid_days": self.valid_days,
            "period": self.period,
            "effective_days": self.effective_days,
            "since": self.since.astimezone(UTC).isoformat() if self.since else None,
            "reference_w": self.reference_w,
            "error_w": self.error_w,
        }


def _utc_timestamp(value: object) -> datetime | None:
    """Decode a UTC timestamp from a stored calibration result."""
    if isinstance(value, str):
        with suppress(ValueError):
            stamp = datetime.fromisoformat(value)
            if stamp.tzinfo == UTC:
                return stamp
    return None


def result_from_storage(value: object, *, now: datetime) -> CalibrationResult | None:
    """Validate a stored result independently of the current Recorder policy."""
    if not isinstance(value, Mapping):
        return None
    slope, offset = value.get("slope"), value.get("offset_w")
    reference, error = value.get("reference_w"), value.get("error_w")
    valid, days = value.get("valid_days"), value.get("effective_days")
    period = value.get("period")
    updated = _utc_timestamp(value.get("updated_at"))
    raw_since = value.get("since")
    since = _utc_timestamp(raw_since)
    if (
        not all(
            type(number) in (int, float) and isfinite(number)
            for number in (slope, offset, reference, error)
        )
        or slope <= 0
        or reference <= 0
        or error < 0
        or type(valid) is not int
        or type(days) is not int
        or days <= 0
        or not min(3, days) <= valid <= days
        or period not in ("3", "7", "14", "system")
        or (period != "system" and days > int(period))
        or updated is None
        or updated > now
        or (raw_since is not None and (since is None or since > updated))
    ):
        return None
    return CalibrationResult(
        line=Calibration(slope, offset),
        updated_at=updated,
        valid_days=valid,
        period=period,
        effective_days=days,
        since=since,
        reference_w=reference,
        error_w=error,
    )


def result_from_fit(
    fit: Fit,
    *,
    period: CalibrationPeriod,
    days: int,
    since: datetime | None,
    updated_at: datetime,
) -> CalibrationResult | None:
    """Capture statistics and scope for one successful fit."""
    if fit.line is None or fit.error_w is None:
        return None
    return CalibrationResult(
        line=fit.line,
        updated_at=updated_at,
        valid_days=fit.valid_days,
        period=period,
        effective_days=days,
        since=since,
        reference_w=fit.reference_w,
        error_w=fit.error_w,
    )


@dataclass(frozen=True)
class CalibrationOptions:
    """User preferences independent of Recorder availability or retention."""

    mode: CalibrationMode = "off"
    period: CalibrationPeriod | None = None
    since: datetime | None = None
    manual_result: CalibrationResult | None = None
    needs_recalibration: bool = False

    @property
    def scope(self) -> tuple[CalibrationPeriod | None, datetime | None]:
        """Return the history limits that determine whether Auto can reuse a fit."""
        return self.period, self.since

    def as_dict(self) -> dict[str, object]:
        """Store only the configured preferences and the retained manual result."""
        saved: dict[str, object] = {"mode": self.mode}
        if self.period is not None:
            saved["period"] = self.period
        if self.since is not None:
            saved["since"] = self.since.astimezone(UTC).isoformat()
        if self.manual_result is not None:
            saved["manual_result"] = self.manual_result.as_dict()
        if self.needs_recalibration:
            saved["needs_recalibration"] = True
        return saved


def calibration_options(options: Mapping[str, object]) -> CalibrationOptions:
    """Read saved limits once, disabling Auto if a malformed limit would widen it."""
    saved = options.get(CONST_SOLAR_CALIBRATION)
    if not isinstance(saved, Mapping):
        return CalibrationOptions()

    mode = saved.get("mode")
    period = saved.get("period")
    raw_since = saved.get("since")
    since = None
    if isinstance(raw_since, str):
        with suppress(ValueError):
            parsed = datetime.fromisoformat(raw_since)
            if parsed.tzinfo is not None:
                since = parsed.astimezone(UTC)

    valid_period = period in (None, "3", "7", "14", "system")
    if mode not in ("direct", "auto", "manual") or (
        mode == "auto"
        and (not valid_period or (raw_since is not None and since is None))
    ):
        mode = "off"
    return CalibrationOptions(
        mode=mode,
        period=period if valid_period else None,
        since=since,
        manual_result=result_from_storage(
            saved.get("manual_result"), now=datetime.now(UTC)
        ),
        needs_recalibration=saved.get("needs_recalibration") is True,
    )


def build_solar_specs(solar_measurement_types: list[str] | None) -> list[RegisterSpec]:
    """Build registers for the selected solar measurements."""
    selected = set(
        DEFAULT_SOLAR_MEASUREMENTS
        if solar_measurement_types is None
        else solar_measurement_types
    )
    return [
        RegisterSpec(
            key=measurement,
            kind=kind,
            device_index=CONF_ECOMAIN_SOLAR_DEVICE_INDEX,
            address=address,
            regs=width,
            scale=scale,
            measurement_type=measurement,
            signed=signed,
        )
        for measurement, (address, width, scale, signed, kind) in _SOLAR_LAYOUT.items()
        if measurement in selected
    ]
