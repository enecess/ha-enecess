"""Calculate ecoSolarMonitor baseline and optimizable power."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Calibration:
    """Linear correction from estimated power to baseline power."""

    slope: float
    offset_w: float


def power_values(
    estimated_w: float, actual_w: float, calibration: Calibration
) -> tuple[float, float]:
    """Return the baseline and the gap to actual generation, both in watts."""
    if estimated_w <= 0:
        return 0.0, 0.0
    baseline = max(0.0, calibration.slope * estimated_w + calibration.offset_w)
    return baseline, max(0.0, baseline - max(0.0, actual_w))
