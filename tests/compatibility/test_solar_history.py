"""Exercise completed ecoSolarMonitor intervals with real HA entity identities."""

import asyncio
from datetime import UTC, datetime, timedelta
from math import inf, nan
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import statistics
from homeassistant.helpers import entity_registry
from homeassistant.helpers.recorder import DATA_INSTANCE
from sqlalchemy.exc import SQLAlchemyError

from custom_components.enecess.ecomain.solar.history import (
    Retention,
    async_read_samples,
    history_window,
    period_choices,
    recorder_retention,
)
from custom_components.enecess.ecomain.solar.model import (
    CalibrationOptions,
    calibration_options,
)
from test_runtime import SERIAL, RealHARuntimeFixture


class HistoryPolicyTests(unittest.TestCase):
    def test_retention_and_complete_local_windows(self):
        self.assertEqual(period_choices(2), (("system", 2),))
        self.assertEqual(period_choices(7), (("3", 3), ("system", 7)))
        self.assertEqual(period_choices(10), (("3", 3), ("7", 7), ("system", 10)))
        self.assertEqual(period_choices(14), (("3", 3), ("7", 7), ("system", 14)))
        self.assertEqual(period_choices(30), (("3", 3), ("7", 7), ("14", 14), ("system", 30)))
        for limit, default, days in ((2, "system", 2), (14, "system", 14), (30, "14", 14)):
            retention = Retention(limit, auto_purge=False)
            self.assertEqual(retention.default_period, default)
            self.assertEqual(retention.effective_days(None), days)
            self.assertEqual(retention.effective_days("system"), limit)

        local = ZoneInfo("Asia/Shanghai")
        now = datetime(2026, 12, 21, 12, tzinfo=local)
        since = datetime(2026, 12, 18, 14, 32, tzinfo=local)
        end = datetime(2026, 12, 20, 16, tzinfo=UTC)
        aligned = datetime(2026, 12, 18, 6, 35, tzinfo=UTC)
        self.assertEqual(history_window(now, 10, since), (aligned, end))
        self.assertEqual(history_window(now, 10, aligned), (aligned, end))
        self.assertEqual(
            history_window(now, 10, aligned + timedelta(microseconds=1)),
            (datetime(2026, 12, 18, 6, 40, tzinfo=UTC), end),
        )
        self.assertEqual(
            history_window(now, 10, since - timedelta(days=9)),
            (datetime(2026, 12, 11, 4, tzinfo=UTC), end),
        )
        self.assertIsNone(history_window(now, 10, end - timedelta(minutes=4)))
        self.assertIsNone(history_window(now, 10, now))

    def test_local_midnight_before_spring_clock_change(self):
        now = datetime(2026, 3, 29, 12, tzinfo=ZoneInfo("Europe/Berlin"))
        self.assertEqual(
            history_window(now, 1, None),
            (datetime(2026, 3, 28, 11, tzinfo=UTC), datetime(2026, 3, 28, 23, tzinfo=UTC)),
        )

    def test_repeated_midnight_excludes_both_occurrences_from_history(self):
        now = datetime(2026, 10, 25, 0, 10, tzinfo=ZoneInfo("Atlantic/Azores"), fold=1)
        self.assertEqual(
            history_window(now, 1, None),
            (datetime(2026, 10, 24, 0, 10, tzinfo=UTC), datetime(2026, 10, 25, tzinfo=UTC)),
        )

    def test_fixed_period_survives_retention_changes_and_since_is_utc(self):
        saved = {"mode": "auto", "period": "14", "since": "2026-12-18T14:32:00+08:00"}
        options = calibration_options({"solar_calibration": saved})
        self.assertEqual(
            options, CalibrationOptions("auto", "14", datetime(2026, 12, 18, 6, 32, tzinfo=UTC))
        )
        self.assertIs(options.since.tzinfo, UTC)
        self.assertEqual(Retention(7, True).effective_days(options.period), 7)
        self.assertEqual(Retention(30, True).effective_days(options.period), 14)
        self.assertEqual(saved["period"], "14")
        self.assertEqual(calibration_options({}), CalibrationOptions("off", None, None))
        self.assertEqual(
            calibration_options({"solar_calibration": {"mode": "auto"}}),
            CalibrationOptions("auto", None, None),
        )

    def test_invalid_saved_limits_do_not_silently_expand_auto_history(self):
        for invalid in (
            {"since": "2026-12-18T14:32:00"},
            {"since": "unknown"},
            {"since": 42},
            {"period": "5"},
            {"period": 3},
        ):
            with self.subTest(invalid=invalid):
                options = {"solar_calibration": {"mode": "auto", **invalid}}
                self.assertEqual(calibration_options(options).mode, "off")
                options["solar_calibration"]["mode"] = "direct"
                self.assertEqual(calibration_options(options).mode, "direct")
        for saved in (None, "auto", {"mode": "invalid"}):
            self.assertEqual(calibration_options({"solar_calibration": saved}).mode, "off")


def power_row(start: datetime, mean: float | None, low: float, high: float):
    """Mirror Recorder's epoch-second rows after the requested unit conversion."""
    return {
        "start": start.timestamp(),
        "end": start.timestamp() + 300,
        "mean": mean,
        "min": low,
        "max": high,
    }


class SolarHistoryTests(RealHARuntimeFixture):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.entry = self.make_entry("local")
        self.hass.config_entries.async_update_entry(
            self.entry,
            data={
                **self.entry.data,
                "ecomain_firmware_version": 140,
                "ecomain_selected_slaves": [4],
            },
        )
        self.registry = entity_registry.async_get(self.hass)
        self.estimate = self.register_source("solar_estimated_power", "sensor.roof_reference")
        self.actual = self.register_source("solar_actual_power", "sensor.roof_output")
        ready = self.hass.loop.create_future()
        ready.set_result(True)
        self.recorder = SimpleNamespace(
            keep_days=7,
            auto_purge=False,
            enabled=True,
            entity_filter=None,
            async_db_ready=ready,
            async_add_executor_job=Mock(wraps=self.hass.async_add_executor_job),
        )
        self.hass.config.components.add("recorder")
        self.hass.data[DATA_INSTANCE] = self.recorder
        self.start = datetime(2026, 12, 18, 6, 35, tzinfo=UTC)
        self.end = datetime(2026, 12, 20, 16, tzinfo=UTC)

    def register_source(self, key, renamed):
        registered = self.registry.async_get_or_create(
            "sensor",
            "enecess",
            f"ecomain:{SERIAL}:sub_4:key_{key}:mode_local",
            config_entry=self.entry,
            suggested_object_id=key,
        )
        self.registry.async_update_entity(registered.entity_id, new_entity_id=renamed)
        self.hass.states.async_set(renamed, "3.5", {"unit_of_measurement": "kW"})
        return renamed

    async def test_renamed_powers_pair_by_utc_start(self):
        second = self.start + timedelta(minutes=5)
        third = self.start + timedelta(minutes=10)
        data = {
            self.estimate: [
                power_row(self.start, 4000, 3950, 4010),
                power_row(second, 2000, 1900, 2100),
                power_row(third, 3000, 2900, 3100),
            ],
            self.actual: [
                power_row(third, None, 0, 3000),
                power_row(self.start, 3500, 3490, 3510),
                power_row(third + timedelta(minutes=5), 3700, 3600, 3720),
            ],
        }
        with patch.object(statistics, "statistics_during_period", return_value=data) as query:
            samples = await async_read_samples(self.hass, self.entry, self.start, self.end)
        self.assertEqual(query.call_args.args[:3], (self.hass, self.start, self.end))
        self.assertEqual(
            query.call_args.args[3:7],
            ({self.estimate, self.actual}, "5minute", {"power": "W"}, {"mean", "min", "max"}),
        )
        self.assertEqual(self.recorder.async_add_executor_job.call_count, 1)
        self.assertEqual([(s.estimated_w, s.actual_w) for s in samples], [(4000, 3500)])
        self.assertEqual(samples[0].start, self.start)
        self.assertIs(samples[0].start.tzinfo, UTC)
        self.assertEqual((samples[0].estimated_span_w, samples[0].actual_span_w), (60, 20))

    async def test_no_imputation_of_incomplete_or_invalid_intervals(self):
        valid = power_row(self.start, 100, 90, 120)
        for row in (
            {**valid, "end": self.start.timestamp() + 299},
            {**valid, "end": self.start.timestamp() + 600},
            {**valid, "mean": nan},
            {**valid, "min": -inf},
            {**valid, "max": None},
            {**valid, "min": 150},
            power_row(self.start - timedelta(minutes=5), 90, 80, 100),
            power_row(self.start + timedelta(minutes=2), 90, 80, 100),
            power_row(self.end, 90, 80, 100),
        ):
            with (
                self.subTest(row=row),
                patch.object(
                    statistics,
                    "statistics_during_period",
                    return_value={self.estimate: [row], self.actual: [row]},
                ),
            ):
                self.assertEqual(
                    await async_read_samples(self.hass, self.entry, self.start, self.end), []
                )

    async def test_legacy_local_entry_without_mode_can_have_empty_history(self):
        self.hass.config_entries.async_update_entry(
            self.entry,
            data={key: value for key, value in self.entry.data.items() if key != "mode"},
        )
        with patch.object(statistics, "statistics_during_period", return_value={}) as query:
            self.assertEqual(
                await async_read_samples(self.hass, self.entry, self.start, self.end), []
            )
        self.assertEqual(query.call_args.args[3], {self.estimate, self.actual})

    async def test_no_query_without_a_recorded_source_or_complete_range(self):
        with patch.object(statistics, "statistics_during_period") as query:
            self.assertEqual(
                await async_read_samples(self.hass, self.entry, self.end, self.end), []
            )
            self.recorder.entity_filter = lambda entity_id: entity_id != self.actual
            self.assertIsNone(await async_read_samples(self.hass, self.entry, self.start, self.end))
            self.recorder.entity_filter = None
            self.registry.async_update_entity(
                self.estimate, disabled_by=entity_registry.RegistryEntryDisabler.USER
            )
            self.assertIsNone(await async_read_samples(self.hass, self.entry, self.start, self.end))
            self.registry.async_remove(self.estimate)
            self.assertIsNone(await async_read_samples(self.hass, self.entry, self.start, self.end))
        query.assert_not_called()

    async def test_live_retention_and_unavailable_recorder(self):
        self.assertEqual(recorder_retention(self.hass), Retention(7, False))
        self.recorder.keep_days = 30
        self.recorder.auto_purge = True
        self.assertEqual(recorder_retention(self.hass), Retention(30, True))
        with patch.object(statistics, "statistics_during_period") as query:
            self.recorder.enabled = False
            self.assertIsNone(recorder_retention(self.hass))
            self.assertIsNone(await async_read_samples(self.hass, self.entry, self.start, self.end))
            del self.hass.data[DATA_INSTANCE]
            self.hass.config.components.remove("recorder")
            self.assertIsNone(recorder_retention(self.hass))
            self.assertIsNone(await async_read_samples(self.hass, self.entry, self.start, self.end))
        query.assert_not_called()

    async def test_recorder_owns_readiness_across_refresh_cancellation(self):
        ready = self.recorder.async_db_ready = self.hass.loop.create_future()
        with patch.object(statistics, "statistics_during_period") as query:
            refresh = asyncio.create_task(
                async_read_samples(self.hass, self.entry, self.start, self.end)
            )
            await asyncio.sleep(0)
            refresh.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await refresh
            self.assertFalse(ready.cancelled())
            ready.set_result(False)
            self.assertIsNone(await async_read_samples(self.hass, self.entry, self.start, self.end))
        query.assert_not_called()

    async def test_thirty_days_are_ordered_and_do_not_double_count_batch_edges(self):
        start = datetime(2026, 11, 1, tzinfo=UTC)
        first = datetime(2026, 11, 15, tzinfo=UTC)
        second = datetime(2026, 11, 29, tzinfo=UTC)
        end = datetime(2026, 12, 1, tzinfo=UTC)
        times = [start, first - timedelta(minutes=5), first, second, end - timedelta(minutes=5)]
        rows = [power_row(t, 800, 750, 850) for t in reversed(times)]
        data = {self.estimate: rows, self.actual: rows}
        with patch.object(statistics, "statistics_during_period", return_value=data) as query:
            samples = await async_read_samples(self.hass, self.entry, start, end)
        self.assertEqual(
            [call.args[1:3] for call in query.call_args_list],
            [(start, first), (first, second), (second, end)],
        )
        self.assertEqual([s.start for s in samples], times)

    async def test_failed_later_batch_discards_earlier_pairs(self):
        row = power_row(self.start, 800, 750, 850)
        with patch.object(
            statistics,
            "statistics_during_period",
            side_effect=[
                {self.estimate: [row], self.actual: [row]},
                SQLAlchemyError("query failed"),
            ],
        ):
            self.assertIsNone(
                await async_read_samples(
                    self.hass, self.entry, self.start, self.start + timedelta(days=15)
                )
            )
