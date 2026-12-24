"""Offline tests for ecoSolarMonitor power calibration."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
import importlib.util
from pathlib import Path
from random import Random
from statistics import median
import sys
import unittest


class SolarCalibrationTests(unittest.TestCase):
    def setUp(self):
        path = (
            Path(__file__).resolve().parents[1]
            / "custom_components/enecess/ecomain/solar/calibration.py"
        )
        self.assertTrue(path.exists(), "Solar calibration module is missing")
        spec = importlib.util.spec_from_file_location("solar_calibration_under_test", path)
        self.calibration = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.calibration
        self.addCleanup(sys.modules.pop, spec.name)
        spec.loader.exec_module(self.calibration)

    def test_gap_preserves_full_deficit_and_ignores_night_offset(self):
        Calibration = self.calibration.Calibration
        power_values = self.calibration.power_values
        line = Calibration(0.9, -100)
        self.assertEqual(power_values(4000, 3500, line), (3500, 0))
        self.assertEqual(power_values(4000, 2200, line), (3500, 1300))
        self.assertEqual(power_values(3000, 2600, line), (2600, 0))
        for actual in (-20, 0):
            self.assertEqual(power_values(4000, actual, line), (3500, 3500))
            self.assertEqual(power_values(4000, actual, Calibration(1, 0)), (4000, 4000))
        self.assertEqual(power_values(5600, 5000, Calibration(1, 0)), (5600, 600))
        self.assertEqual(power_values(0, -20, Calibration(1, 100)), (0, 0))
        self.assertEqual(power_values(4000, 3600, line), (3500, 0))
        self.assertEqual(power_values(-20, 0, Calibration(1, 100)), (0, 0))
        self.assertEqual(power_values(50, 0, line), (0, 0))
        self.assertEqual(power_values(4000.5, 3500.25, Calibration(1, 0)), (4000.5, 500.25))

    def test_baseline_examples_and_strict_drop(self):
        Calibration = self.calibration.Calibration
        baseline_examples = self.calibration.baseline_examples
        baseline_dropped = self.calibration.baseline_dropped
        old, new = Calibration(0.90, 0), Calibration(0.94, -180)
        rows = baseline_examples(new, 6000, old)
        self.assertEqual(rows, ((1500, 1230, 1350), (3000, 2640, 2700), (6000, 5460, 5400)))
        self.assertEqual([b - a for _, b, a in rows], [-120, -60, 60])
        self.assertFalse(baseline_dropped(Calibration(0.81, 0), old, 6000))
        self.assertTrue(baseline_dropped(Calibration(0.90, -300), old, 6000))
        self.assertTrue(baseline_dropped(Calibration(0.80, 55), old, 6000))
        self.assertTrue(baseline_dropped(Calibration(0.90, -270), old, 5999.6))
        self.assertEqual(baseline_examples(new, 6000.8)[-1], (6001, 5461, None))
        self.assertEqual(baseline_examples(new, 6000.51)[-1], (6001, 5461, None))

    def _clean_trace(self):
        levels = [w for w in range(500, 4001, 500) for _ in range(4)]
        start = datetime(2026, 6, 1, 10, tzinfo=UTC)
        return [
            self.calibration.Sample(
                start + timedelta(days=day, minutes=5 * i), w, 0.9 * w - 100, 0, 0
            )
            for day in range(3)
            for i, w in enumerate(levels)
        ]

    def test_both_errors_use_only_final_points(self):
        Calibration = self.calibration.Calibration
        fit_power = self.calibration.fit_power
        clean = self._clean_trace()
        dipped = [*clean[:-1], replace(clean[-1], actual_w=2200)]
        fit = fit_power(dipped, days=3, zone=UTC, comparison=Calibration(0.8, -100))
        self.assertEqual((fit.error_w, fit.comparison_error_w), (0, 200))
        self.assertIsNone(fit_power([], days=3, zone=UTC).error_w)
        self.assertIsNone(fit_power(clean, days=3, zone=UTC).comparison_error_w)

    def test_clean_dips_clouds_and_repeated_flat_tops(self):
        fit_power = self.calibration.fit_power
        clean = self._clean_trace()
        one_dip = [*clean[:-1], replace(clean[-1], actual_w=2200)]
        passing_cloud = clean.copy()
        passing_cloud[-2] = replace(clean[-2], estimated_w=2000, actual_w=1700)
        daily_dip = [
            replace(p, actual_w=2200) if p.estimated_w == 4000 else p for p in clean
        ]
        limited = [replace(p, actual_w=min(p.actual_w, 2700)) for p in clean]
        for case, trace, bins in (
            ("clean", clean, 8),
            ("one dip", one_dip, 8),
            ("passing cloud", passing_cloud, 8),
            ("daily dip", daily_dip, 7),
            ("limited", limited, 6),
        ):
            with self.subTest(case=case):
                fit = fit_power(trace, days=3, zone=UTC)
                self.assertEqual(
                    (fit.valid_days, fit.bins, fit.reference_w), (3, bins, 4000)
                )
                self.assertIsNotNone(fit.line)
                self.assertAlmostEqual(fit.line.slope, 0.9)
                self.assertAlmostEqual(fit.line.offset_w, -100)
                self.assertAlmostEqual(
                    self.calibration.power_values(4000, 2200, fit.line)[1], 1300
                )

    def test_short_sparse_and_flat_histories(self):
        fit_power = self.calibration.fit_power
        clean = self._clean_trace()
        two_days = clean[:64]
        three_levels = [p for p in clean if p.estimated_w <= 1500]
        zero_range = [replace(p, estimated_w=1000) for p in clean]
        decreasing = [replace(p, actual_w=5000 - p.estimated_w) for p in clean]
        for trace, dates, bins in (
            ([], 0, 0),
            ([replace(p, estimated_w=0) for p in clean], 0, 0),
            (two_days, 2, 8),
            (three_levels, 3, 3),
            (zero_range, 3, 1),
            (decreasing, 3, 8),
        ):
            with self.subTest(dates=dates, bins=bins):
                fit = fit_power(trace, days=3, zone=UTC)
                self.assertIsNone(fit.line)
                self.assertEqual((fit.valid_days, fit.bins), (dates, bins))
        self.assertIsNotNone(fit_power(two_days, days=2, zone=UTC).line)

    def test_reference_interpolates_positive_estimates_only(self):
        day = self._clean_trace()[:24:2]
        day[-1] = replace(day[-1], estimated_w=5000)
        day.append(
            replace(day[-1], start=day[-1].start + timedelta(minutes=5), estimated_w=0)
        )
        # Position 10.45 among 12 positive samples lies between 3000 and 5000.
        fit = self.calibration.fit_power(day, days=3, zone=UTC)
        self.assertEqual(fit.reference_w, 3900)

    def test_filters_and_residual_rejection_recheck_day_coverage(self):
        fit_power = self.calibration.fit_power
        day = self._clean_trace()[:24:2]
        day[0] = replace(day[0], estimated_w=300, actual_w=170, actual_span_w=600)
        fit = fit_power(day, days=1, zone=UTC)
        self.assertEqual(fit.reference_w, 3000)
        self.assertIsNotNone(fit.line)
        for fields in (
            {"estimated_w": 299},
            {"actual_w": 0},
            {"actual_w": -5},
            {"actual_span_w": 601},
            {"estimated_span_w": 601},
            {"actual_w": 100},
        ):
            with self.subTest(fields=fields):
                changed = [replace(day[0], **fields), *day[1:]]
                fit = fit_power(changed, days=1, zone=UTC)
                self.assertIsNone(fit.line)
                self.assertEqual(fit.valid_days, 0)

    def test_flat_tops_do_not_cross_gaps_or_local_dates(self):
        fit_power = self.calibration.fit_power
        day = self._clean_trace()[:32]
        # Local midnight splits a flat level between the first 12 and next 20 points.
        day[12:16] = [replace(p, actual_w=1250) for p in day[12:16]]
        zone = timezone(timedelta(hours=13))
        self.assertIsNotNone(fit_power(day, days=2, zone=zone).line)
        capped = [replace(p, actual_w=min(800, p.actual_w)) for p in day[:12]]
        self.assertEqual(fit_power(capped, days=3, zone=UTC).valid_days, 0)
        split = capped[:8] + [
            replace(p, start=p.start + timedelta(minutes=5)) for p in capped[8:]
        ]
        self.assertEqual(fit_power(split, days=3, zone=UTC).valid_days, 1)

    def test_more_samples_on_one_day_do_not_outvote_two_other_days(self):
        clean = self._clean_trace()
        dense = [
            replace(p, start=p.start + timedelta(hours=3 * i), actual_w=p.actual_w - 30)
            for i in range(3)
            for p in clean[:32]
        ]
        fit = self.calibration.fit_power(dense + clean[32:], days=3, zone=UTC)
        self.assertIsNotNone(fit.line)
        self.assertAlmostEqual(fit.line.offset_w, -100)

    def test_losing_an_entire_day_to_outliers_prevents_a_new_fit(self):
        clean = self._clean_trace()
        poor_day = [replace(p, actual_w=p.actual_w / 2) for p in clean[:32]]
        fit = self.calibration.fit_power(poor_day + clean[32:], days=3, zone=UTC)
        self.assertIsNone(fit.line)
        self.assertEqual(fit.valid_days, 2)

    def test_noise_preserves_gap_and_high_power_baseline_under_daily_clipping(self):
        fit_power = self.calibration.fit_power
        power_values = self.calibration.power_values
        rng = Random(20261221)
        clean = self._clean_trace()
        noisy = [replace(p, actual_w=p.actual_w + rng.randint(-8, 8)) for p in clean]
        dipped = [
            replace(p, actual_w=p.actual_w - 1300) if p.estimated_w == 4000 else p
            for p in noisy
        ]
        limited = [
            replace(p, actual_w=min(c.actual_w, 2700) + (p.actual_w - c.actual_w))
            for p, c in zip(noisy, clean, strict=True)
        ]
        normal = fit_power(noisy, days=3, zone=UTC).line
        shaded = fit_power(dipped, days=3, zone=UTC).line
        capped = fit_power(limited, days=3, zone=UTC).line
        self.assertIsNotNone(normal)
        self.assertIsNotNone(shaded)
        self.assertIsNotNone(capped)
        error = median(
            abs(power_values(p.estimated_w, p.actual_w, normal)[0] - p.actual_w)
            for p in noisy
        )
        gap = median(
            power_values(4000, p.actual_w, shaded)[1]
            for p in dipped
            if p.estimated_w == 4000
        )
        self.assertLessEqual(error, 8)
        self.assertAlmostEqual(gap, 1300, delta=12)
        self.assertAlmostEqual(
            power_values(4000, 0, capped)[0], power_values(4000, 0, normal)[0], delta=12
        )
