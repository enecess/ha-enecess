"""Calculate ecoSolarMonitor baseline and optimizable power."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, tzinfo
from itertools import combinations
from math import ceil, isfinite
from operator import attrgetter
from statistics import median, quantiles

_MIN_INTERVALS_PER_DAY = 12
_MIN_BASELINE_RATIO = 0.9
_BANDS = 8
_INTERVAL = timedelta(minutes=5)

type _Point = tuple[float, float]


@dataclass(frozen=True)
class Calibration:
    """Linear correction from estimated power to baseline power."""

    slope: float
    offset_w: float


@dataclass(frozen=True)
class Sample:
    """Paired five-minute means and max-minus-min spans with an aware UTC start."""

    start: datetime
    estimated_w: float
    actual_w: float
    estimated_span_w: float
    actual_span_w: float


@dataclass(frozen=True)
class Fit:
    """Calibration and remaining evidence, even when a line cannot be fitted."""

    line: Calibration | None
    valid_days: int
    bins: int
    reference_w: float
    error_w: float | None = None
    comparison_error_w: float | None = None


def power_values(
    estimated_w: float, actual_w: float, calibration: Calibration
) -> tuple[float, float]:
    """Return the baseline and the gap to actual generation, both in watts."""
    if estimated_w <= 0:
        return 0.0, 0.0
    baseline = max(0.0, calibration.slope * estimated_w + calibration.offset_w)
    return baseline, max(0.0, baseline - max(0.0, actual_w))


def baseline_examples(
    line: Calibration, reference_w: float, comparison: Calibration | None = None
) -> tuple[tuple[int, int, int | None], ...]:
    """Return whole-watt estimates and both baselines at those same inputs."""
    estimates = (round(reference_w * fraction) for fraction in (0.25, 0.5, 1))
    return tuple(
        (
            w,
            round(power_values(w, 0, line)[0]),
            round(power_values(w, 0, comparison)[0])
            if comparison is not None
            else None,
        )
        for w in estimates
    )


def baseline_dropped(
    line: Calibration, comparison: Calibration, reference_w: float
) -> bool:
    """Check for a drop of more than 10% at half or full reference power."""
    return any(
        power_values(w, 0, line)[0]
        < _MIN_BASELINE_RATIO * power_values(w, 0, comparison)[0]
        for w in (reference_w / 2, reference_w)
    )


def _without_flat_tops(day: list[Sample], reference_w: float) -> list[_Point]:
    """Remove contiguous flat output runs where estimated power varies."""
    excluded = set()
    first = 0
    for last, sample in enumerate(day):
        if last and sample.start - day[last - 1].start != _INTERVAL:
            first = last
        # The longest flat window includes matching samples on both sides of a change.
        while first < last:
            actual = [p.actual_w for p in day[first : last + 1]]
            if max(actual) - min(actual) <= 0.005 * reference_w:
                break
            first += 1
        if last - first + 1 >= 3:
            estimated = [p.estimated_w for p in day[first : last + 1]]
            if max(estimated) - min(estimated) >= 0.05 * reference_w:
                excluded.update(range(first, last + 1))
    return [(p.estimated_w, p.actual_w) for i, p in enumerate(day) if i not in excluded]


def _median_point(points: list[_Point]) -> _Point:
    return median(t for t, _ in points), median(a for _, a in points)


def _fit_days(groups: list[list[_Point]], days: int, reference_w: float) -> Fit:
    """Give each date one vote per band, then each band one representative."""
    bands: dict[int, list[_Point]] = defaultdict(list)
    for group in groups:
        daily: dict[int, list[_Point]] = defaultdict(list)
        for point in group:
            band = min(_BANDS, ceil(_BANDS * point[0] / reference_w))
            daily[band].append(point)
        for band, points in daily.items():
            bands[band].append(_median_point(points))

    if len(groups) < min(3, days) or len(bands) < 4:
        return Fit(None, len(groups), len(bands), reference_w)

    representatives = [_median_point(points) for points in bands.values()]
    slope = median(
        (a2 - a1) / (t2 - t1) for (t1, a1), (t2, a2) in combinations(representatives, 2)
    )
    offset = median(a - slope * t for t, a in representatives)
    line = None
    if slope > 0 and isfinite(slope) and isfinite(offset):
        line = Calibration(slope, offset)
    return Fit(line, len(groups), len(bands), reference_w)


def fit_power(
    samples: Sequence[Sample],
    *,
    days: int,
    zone: tzinfo,
    comparison: Calibration | None = None,
) -> Fit:
    """Fit a day-balanced baseline and refit once after rejecting outliers."""
    positive = [p.estimated_w for p in samples if p.estimated_w > 0]
    if not positive:
        return Fit(None, 0, 0, 0.0)
    reference_w = quantiles(positive, n=20, method="inclusive")[-1]
    if not isfinite(reference_w):
        return Fit(None, 0, 0, 0.0)

    by_date: dict[date, list[Sample]] = defaultdict(list)
    for p in sorted(samples, key=attrgetter("start")):
        if (
            p.estimated_w >= 0.1 * reference_w
            and p.actual_w > 0
            and p.estimated_span_w <= 0.2 * reference_w
            and p.actual_span_w <= 0.2 * reference_w
        ):
            by_date[p.start.astimezone(zone).date()].append(p)

    groups = (_without_flat_tops(day, reference_w) for day in by_date.values())
    valid = [group for group in groups if len(group) >= _MIN_INTERVALS_PER_DAY]
    initial = _fit_days(valid, days, reference_w)
    line = initial.line
    if line is None:
        return initial

    def residual(point: _Point) -> float:
        return point[1] - (line.slope * point[0] + line.offset_w)

    errors = [residual(point) for group in valid for point in group]
    center = median(errors)
    mad = median(abs(error - center) for error in errors)
    limit = max(4.5 * mad, 0.01 * reference_w)
    cleaned = (
        [point for point in group if abs(residual(point) - center) <= limit]
        for group in valid
    )
    retained = [group for group in cleaned if len(group) >= _MIN_INTERVALS_PER_DAY]
    fit = _fit_days(retained, days, reference_w)
    if fit.line is None:
        return fit

    def median_error(calibration: Calibration) -> float:
        return median(
            abs(power_values(t, a, calibration)[0] - a)
            for group in retained
            for t, a in group
        )

    return replace(
        fit,
        error_w=median_error(fit.line),
        comparison_error_w=median_error(comparison) if comparison is not None else None,
    )
