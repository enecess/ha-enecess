"""Offline tests for ecoSolarMonitor power calibration."""

import importlib.util
from pathlib import Path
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
