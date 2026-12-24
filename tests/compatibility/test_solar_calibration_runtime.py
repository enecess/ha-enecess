"""Exercise solar calibration through real HA entries, coordinators and storage."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from threading import get_ident
from unittest.mock import Mock, patch

from homeassistant.config_entries import current_entry
from homeassistant.helpers.storage import Store

from custom_components import enecess
from custom_components.enecess.ecomain import sensor as sensor_platform
from custom_components.enecess.ecomain.selection import calibration_keys
from custom_components.enecess.ecomain.solar import history, model, runtime as solar
from custom_components.enecess.ecomain.solar.calibration import Calibration, Sample, fit_power
from custom_components.enecess.ecomain.solar.history import Retention
from custom_components.enecess.ecomain.solar.model import CalibrationOptions
from custom_components.enecess.flows.ecomain import calibration_display as display
from test_ecomain_solar import SolarClient
from test_runtime import RealHARuntimeFixture

NOW = datetime(2026, 6, 4, 12, tzinfo=timezone(timedelta(hours=2)))
LINE = Calibration(0.9, -100)
AUTO = {"mode": "auto", "period": "7"}
MANUAL = {"mode": "manual", "period": "7"}
SAVED = {
    "slope": 0.9, "offset_w": 0, "updated_at": "2026-06-04T10:00:00+00:00",
    "valid_days": 3, "period": "7", "effective_days": 7, "since": None,
    "reference_w": 4000, "error_w": 0,
}


def trace(slope=0.9, offset=-100):
    """Three well-covered dates with a 4000 W reference."""
    return [
        Sample(
            datetime(2026, 6, day, 10, tzinfo=UTC) + timedelta(minutes=5 * i),
            w, slope * w + offset, 0, 0,
        )
        for day in (1, 2, 3)
        for i, w in enumerate(w for w in range(500, 4001, 500) for _ in range(4))
    ]


class SolarCalibrationRuntimeTests(RealHARuntimeFixture):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.entry = self.make_entry("local")
        self.addCleanup(current_entry.reset, current_entry.set(self.entry))
        self.manager = self.hass.config_entries
        self.options = {"ecomain_selected_slaves": [4], "solar_calibration": AUTO}
        self.manager.async_update_entry(self.entry, options=self.options)
        self.store = Store(self.hass, 1, f"enecess.{self.entry.entry_id}.solar_calibration")
        self.clock = self.enterContext(patch.object(solar, "dt_util"))
        self.option_clock = self.enterContext(patch.object(model, "datetime", wraps=datetime))
        self.set_time(NOW)
        self.policy = self.enterContext(
            patch.object(solar, "recorder_retention", return_value=Retention(10, True))
        )
        self.read = self.enterContext(
            patch.object(history, "async_read_samples", return_value=trace())
        )
        self.daily = self.enterContext(patch.object(solar, "async_track_time_change"))
        self.expiry = self.enterContext(patch.object(solar, "async_track_point_in_utc_time"))
        self.forward = self.enterContext(patch.object(self.manager, "async_forward_entry_setups"))
        self.unload = self.enterContext(
            patch.object(self.manager, "async_unload_platforms", return_value=True)
        )
        self.reader = self.mocks["read_holding_registers"]
        self.legacy_reader = self.reader.side_effect
        client = SolarClient()
        client.power_w = {4006: 4000, 4008: 2200}
        self.reader.side_effect = client.read_holding_registers

    def set_time(self, now):
        self.clock.now.return_value = now
        self.clock.utcnow.return_value = now.astimezone(UTC)
        self.option_clock.now.return_value = now.astimezone(UTC)

    async def start(self):
        self.assertTrue(await enecess.async_setup_entry(self.hass, self.entry))
        await self.hass.async_block_till_done(wait_background_tasks=True)
        return self.entry.runtime_data.solar

    async def unload_entry(self):
        self.assertTrue(await enecess.async_unload_entry(self.hass, self.entry))
        await self.entry._async_process_on_unload(self.hass)

    async def power_entities(self):
        entities = []
        await sensor_platform.async_setup_entry(self.hass, self.entry, entities.extend)
        by_key = {entity.entity_description.key: entity for entity in entities}
        self.assertIn("solar_baseline_power", by_key)
        return by_key["solar_baseline_power"], by_key["solar_optimizable_power"]

    async def apply_calibration(self, calibration):
        self.manager.async_update_entry(
            self.entry, options={**self.options, "solar_calibration": calibration}
        )
        await self.hass.async_block_till_done(wait_background_tasks=True)

    async def test_manual_restores_without_recorder_after_30_days(self):
        self.read.return_value = trace(0.9, 0)
        auto = await self.start()
        saved = auto.active_result.as_dict()
        self.assertEqual(saved, SAVED)
        await self.unload_entry()
        for mock in (self.read, self.daily, self.expiry, self.policy):
            mock.reset_mock()
        self.set_time(NOW + timedelta(days=30))
        self.policy.return_value = None
        manual = {
            **MANUAL, "manual_result": saved, "period": "3",
            "since": self.clock.utcnow().isoformat(), "needs_recalibration": True,
        }
        await self.apply_calibration(manual)
        with patch.object(solar, "calibration_store") as store:
            runtime = await self.start()
            store.return_value.async_load.assert_not_called()
        self.assertIsNotNone(runtime)
        self.assertEqual((runtime.status, runtime.reason), ("ready", None))
        self.assertEqual(runtime.active_result.as_dict(), saved)
        self.assertEqual((runtime.valid_days, runtime.effective_days), (3, 7))
        self.assertEqual(runtime.updated_at, NOW.astimezone(UTC))
        self.assertTrue(model.calibration_options(self.entry.options).needs_recalibration)
        baseline, gap = await self.power_entities()
        self.assertEqual([baseline.native_value, gap.native_value], [3600, 1400])
        coordinator = self.entry.runtime_data.coordinator
        for source in ("solar_estimated_power", "solar_actual_power"):
            coordinator.async_set_updated_data({source: 6000})
            self.assertFalse(baseline.available)
            self.assertFalse(gap.available)
        for estimated, actual, expected in (
            (0, 0, (0, 0)),
            (-1, 200, (0, 0)),
            (4000, -20, (3600, 3600)),
            (6000, 4200, (5400, 1200)),
            (6000, 4000, (5400, 1400)),
        ):
            coordinator.async_set_updated_data(
                {"solar_estimated_power": estimated, "solar_actual_power": actual}
            )
            self.assertEqual((baseline.native_value, gap.native_value), expected)
        self.policy.assert_not_called()
        self.read.assert_not_awaited()
        self.daily.assert_not_called()
        self.expiry.assert_not_called()
        await self.unload_entry()

    async def test_manual_invalid_result_waits(self):
        await self.store.async_save(SAVED)
        for result in (
            None, {}, {**SAVED, "slope": 0}, {**SAVED, "valid_days": 2},
            {**SAVED, "updated_at": "2026-06-05T10:00:00+00:00"},
        ):
            with self.subTest(result=result):
                manual = MANUAL if result is None else {**MANUAL, "manual_result": result}
                await self.apply_calibration(manual)
                runtime = await self.start()
                self.assertIsNotNone(runtime)
                baseline, gap = await self.power_entities()
                self.assertEqual(
                    (runtime.status, baseline.native_value, gap.native_value), ("pending", None, None)
                )
                self.assertIsNone(runtime.active_result)
                self.assertFalse(baseline.available)
                self.assertFalse(gap.available)
                await self.unload_entry()
        self.assertEqual(await self.store.async_load(), SAVED)
        self.read.assert_not_awaited()
        self.daily.assert_not_called()
        self.expiry.assert_not_called()

    async def test_manual_replacement_updates_both_entities(self):
        await self.apply_calibration(MANUAL)
        runtime = await self.start()
        self.assertIsNotNone(runtime)
        baseline, gap = await self.power_entities()
        self.assertEqual(
            (runtime.status, baseline.native_value, gap.native_value), ("pending", None, None)
        )
        self.reader.reset_mock()
        notify = Mock()
        self.addCleanup(self.entry.runtime_data.coordinator.async_add_listener(notify))
        with patch.object(self.manager, "async_reload") as reload:
            for result, expected in (
                (SAVED, [3600, 1400]),
                (
                    {**SAVED, "period": "system", "effective_days": 2, "valid_days": 2},
                    [3600, 1400],
                ),
                ({**SAVED, "slope": 0.95}, [3800, 1600]),
            ):
                await self.apply_calibration({**MANUAL, "manual_result": result})
                self.assertEqual(runtime.status, "ready")
                self.assertEqual(runtime.active_result.as_dict(), result)
                self.assertEqual([baseline.native_value, gap.native_value], expected)
                notify.assert_called_once_with()
                notify.reset_mock()
            reload.assert_not_awaited()
        self.reader.assert_not_awaited()
        self.read.assert_not_awaited()
        self.daily.assert_not_called()
        self.expiry.assert_not_called()
        await self.unload_entry()

    async def test_manual_preserves_auto_cache_until_limits_change(self):
        await self.start()
        saved = await self.store.async_load()
        self.read.reset_mock()
        manual = {**MANUAL, "manual_result": SAVED}
        with patch.object(self.manager, "async_reload") as reload:
            await self.apply_calibration(manual)
            reload.assert_awaited_once_with(self.entry.entry_id)
        await self.unload_entry()
        runtime = await self.start()
        self.assertIsNotNone(runtime)
        self.assertEqual(runtime.line, Calibration(0.9, 0))
        self.assertEqual(await self.store.async_load(), saved)
        with patch.object(self.manager, "async_reload") as reload:
            manual = {**manual, "period": "3"}
            await self.apply_calibration(manual)
            reload.assert_not_awaited()
            self.assertIsNone(await self.store.async_load())
            self.assertEqual(runtime.active_result.as_dict(), SAVED)
            self.assertEqual(runtime.line, Calibration(0.9, 0))
            await self.apply_calibration({**manual, "mode": "auto"})
            reload.assert_awaited_once_with(self.entry.entry_id)
        self.read.assert_not_awaited()
        await self.unload_entry()
        self.read.return_value = []
        auto = await self.start()
        self.assertEqual((auto.status, auto.effective_days, auto.line), ("learning", 3, None))
        self.read.assert_awaited_once()
        await self.unload_entry()

    async def test_fit_restore_freeze_and_expiry(self):
        loop_thread = get_ident()

        def fit(*args, **kwargs):
            self.assertNotEqual(get_ident(), loop_thread)
            return fit_power(*args, **kwargs)

        with patch.object(history, "fit_power", side_effect=fit):
            runtime = await self.start()
        self.assertEqual((runtime.status, runtime.line, runtime.valid_days), ("ready", LINE, 3))
        last_good_time = NOW.astimezone(UTC)
        self.assertEqual(runtime.updated_at, last_good_time)
        self.assertIs(runtime.updated_at.tzinfo, UTC)
        self.read.assert_awaited_once_with(
            self.hass, self.entry,
            datetime(2026, 5, 28, 10, tzinfo=UTC),
            datetime(2026, 6, 3, 22, tzinfo=UTC),
        )
        self.assertEqual(self.daily.call_args.kwargs, {"hour": 0, "minute": 10, "second": 0})
        self.assertEqual(self.expiry.call_args.args[2], last_good_time + timedelta(days=7))
        saved = await self.store.async_load()
        self.assertFalse(set(saved) & {"samples", "rows", "history", "daily"})
        self.assertEqual((saved["period"], saved["effective_days"], saved["since"]), ("7", 7, None))

        self.set_time(NOW + timedelta(days=1))
        clean = trace()
        self.read.return_value = [
            replace(p, actual_w=p.actual_w / 2) if p.start.day == 1 else p for p in clean
        ]
        await runtime.async_refresh()
        self.assertEqual((runtime.status, runtime.line), ("frozen", LINE))
        self.assertEqual(runtime.reason, "insufficient_history")
        self.assertEqual(runtime.updated_at, last_good_time)
        self.assertEqual((saved["reference_w"], saved["error_w"]), (4000, 0))
        self.assertEqual(runtime.active_result.as_dict(), saved)
        self.assertEqual(runtime.active_result.valid_days, 3)
        self.assertEqual(runtime.active_result.updated_at, last_good_time)
        self.assertEqual(runtime.valid_days, 3)
        await self.unload_entry()

        self.read.return_value = None
        restored = await self.start()
        self.assertEqual((restored.status, restored.line, restored.valid_days), ("frozen", LINE, 3))
        self.assertEqual(restored.reason, "history_unavailable")
        self.assertEqual(restored.updated_at, last_good_time)
        self.assertEqual(restored.active_result.as_dict(), saved)
        # The first candidate misses only at half power, the second only at full power.
        for candidate in (trace(1.0, -500), trace(0.7, 300)):
            self.read.return_value = candidate
            await restored.async_refresh()
            self.assertEqual((restored.status, restored.line), ("frozen", LINE))
            self.assertEqual(restored.reason, "downward_shift")
            self.assertEqual(restored.updated_at, last_good_time)
        self.assertEqual(await self.store.async_load(), saved)

        self.set_time(NOW + timedelta(days=7))
        self.expiry.call_args.args[1](self.clock.utcnow())
        self.assertIsNone(restored.active_result)
        self.assertIsNone(restored.line)
        await self.unload_entry()
        self.set_time(NOW + timedelta(days=8))
        expired = await self.start()
        self.assertIsNone(expired.active_result)
        self.assertIsNone(expired.line)
        self.assertEqual(expired.updated_at, last_good_time)
        self.assertEqual(expired.reason, "downward_shift")
        self.read.return_value = trace(0.95, -100)
        await expired.async_refresh()
        self.assertEqual((expired.status, expired.line), ("ready", Calibration(0.95, -100)))
        self.assertEqual(expired.updated_at, self.clock.utcnow())
        self.assertEqual(
            set(await self.store.async_load()),
            {
                "slope", "offset_w", "updated_at", "valid_days", "period",
                "effective_days", "since", "reference_w", "error_w",
            },
        )
        await self.unload_entry()

    async def test_expiry_shows_only_the_latest_attempted_coverage(self):
        self.register_integration()
        labels = await display._async_labels(self.hass, "en")
        await self.store.async_save(SAVED)
        for samples, expected in (
            ([p for p in trace() if p.start.day != 1], "2 over 7 days"),
            ([], "0 over 7 days"),
            (None, None),
        ):
            with self.subTest(expected=expected):
                self.set_time(NOW + timedelta(days=1))
                self.read.return_value = samples
                runtime = await self.start()
                self.assertEqual(runtime.status, "frozen")
                frozen = display._active_status(self.entry, labels, recorder_available=True)
                self.assertIn("3 over 7 days", frozen)
                self.set_time(NOW + timedelta(days=7))
                self.expiry.call_args.args[1](self.clock.utcnow())
                status = display._active_status(self.entry, labels, recorder_available=True)
                await self.unload_entry()
                self.assertIn("expired", status)
                if expected is None:
                    self.assertNotIn("Valid days", status)
                else:
                    self.assertIn(expected, status)

    async def test_implicit_period_survives_recorder_outage_and_rechecks_retention(self):
        self.manager.async_update_entry(
            self.entry, options={**self.options, "solar_calibration": {"mode": "auto"}}
        )
        for limit, period, days in ((10, "system", 10), (30, "14", 14)):
            with self.subTest(limit=limit):
                self.set_time(NOW)
                self.policy.return_value = Retention(limit, True)
                self.read.return_value = trace()
                runtime = await self.start()
                saved = await self.store.async_load()
                self.assertEqual((saved["period"], saved["effective_days"]), (period, days))
                await self.unload_entry()

                self.set_time(NOW + timedelta(days=1))
                self.read.reset_mock()
                self.policy.return_value = None
                restored = await self.start()
                self.assertEqual((restored.status, restored.line), ("frozen", LINE))
                self.assertEqual(restored.updated_at, runtime.updated_at)
                self.read.assert_not_awaited()
                self.assertEqual(await self.store.async_load(), saved)

                self.policy.return_value = Retention(limit, True)
                self.read.return_value = trace(0.7, 300)
                await restored.async_refresh()
                self.assertEqual((restored.reason, restored.line), ("downward_shift", LINE))
                self.assertEqual(await self.store.async_load(), saved)

                self.policy.return_value = Retention(3, True)
                self.read.return_value = []
                await restored.async_refresh()
                self.assertEqual((restored.status, restored.line), ("learning", None))
                self.assertIsNone(await self.store.async_load())
                await self.unload_entry()

    async def test_missing_policy_cannot_make_an_unrelated_period_a_default(self):
        await self.start()
        await self.unload_entry()
        saved = await self.store.async_load()
        self.manager.async_update_entry(
            self.entry, options={**self.options, "solar_calibration": {"mode": "auto"}}
        )
        self.policy.return_value = None
        for period, days in (("7", 7), ("14", 10), ("system", 30)):
            with self.subTest(period=period, days=days):
                await self.store.async_save({**saved, "period": period, "effective_days": days})
                runtime = await self.start()
                self.assertEqual((runtime.status, runtime.line), ("unavailable", None))
                await self.unload_entry()

    async def test_exact_ten_percent_drop_and_expiry_on_next_refresh(self):
        runtime = await self.start()
        self.read.return_value = trace(0.81, -90)
        await runtime.async_refresh()
        self.assertEqual((runtime.status, runtime.line), ("ready", Calibration(0.81, -90)))
        self.set_time(NOW + timedelta(days=8))
        self.policy.return_value = None
        await runtime.async_refresh()
        self.assertEqual((runtime.status, runtime.line), ("unavailable", None))
        await self.unload_entry()

    async def test_changed_start_unload_and_removal(self):
        await self.start()
        await self.unload_entry()
        since = self.clock.utcnow().isoformat()
        self.manager.async_update_entry(
            self.entry, options={**self.options, "solar_calibration": {**AUTO, "since": since}}
        )
        self.read.reset_mock()
        restricted = await self.start()
        self.assertIsNone(restricted.line)
        self.assertEqual(restricted.status, "learning")
        self.read.assert_not_awaited()
        await self.unload_entry()
        self.manager.async_update_entry(self.entry, options=self.options)
        self.read.return_value = []
        cleared = await self.start()
        self.assertEqual((cleared.status, cleared.line), ("learning", None))
        self.read.return_value = trace()
        await cleared.async_refresh()
        self.assertIsNotNone(await self.store.async_load())
        await self.unload_entry()
        self.manager.async_update_entry(self.entry, options={})
        await enecess.async_remove_entry(self.hass, self.entry)
        self.assertIsNone(await self.store.async_load())

    async def test_reconfigure_cancels_old_read_and_keeps_one_daily_schedule(self):
        runtime = await self.start()
        saved = await self.store.async_load()
        options = CalibrationOptions("auto", "7")
        await runtime.async_reconfigure(options)
        self.read.assert_awaited_once()
        self.assertEqual((runtime.line, await self.store.async_load()), (LINE, saved))

        started = asyncio.Event()
        stopped = asyncio.Event()

        async def read(hass, entry, start, end):
            if not started.is_set():
                started.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    stopped.set()
            self.assertTrue(stopped.is_set())
            self.assertIsNone(runtime.line)
            self.assertIsNone(await self.store.async_load())
            return []

        self.reader.reset_mock()
        self.read.side_effect = read
        self.daily.call_args.args[1](NOW)
        await asyncio.wait_for(started.wait(), 1)
        await runtime.async_reconfigure(replace(options, period="3"))
        self.assertTrue(stopped.is_set())
        self.assertEqual((runtime.status, runtime.effective_days, runtime.line), ("learning", 3, None))
        self.assertEqual(self.read.await_count, 3)
        self.assertEqual(self.read.call_args.args[2], datetime(2026, 6, 1, 10, tzinfo=UTC))
        self.expiry.return_value.assert_called_once_with()
        self.daily.assert_called_once()
        self.daily.return_value.assert_not_called()
        self.reader.assert_not_awaited()
        self.read.side_effect = None
        self.read.return_value = trace(0.7, 300)
        self.daily.call_args.args[1](NOW)
        await self.hass.async_block_till_done(wait_background_tasks=True)
        self.assertEqual(runtime.line, Calibration(0.7, 300))
        await self.unload_entry()

    async def test_applied_start_only_recomputes_once_and_can_be_removed(self):
        runtime = await self.start()
        self.reader.reset_mock()
        self.read.reset_mock()
        self.read.return_value = []
        changed = {**AUTO, "since": "2026-06-02T08:32:00+00:00"}
        with patch.object(self.manager, "async_reload") as reload:
            self.manager.async_update_entry(
                self.entry, options={**self.options, "solar_calibration": changed}
            )
            await self.hass.async_block_till_done(wait_background_tasks=True)
            self.assertEqual((runtime.status, runtime.line), ("learning", None))
            self.assertIsNone(await self.store.async_load())
            self.read.assert_awaited_once()
            self.assertEqual(self.read.call_args.args[2], datetime(2026, 6, 2, 8, 35, tzinfo=UTC))
            self.manager.async_update_entry(self.entry, title="Renamed fictional entry")
            await self.hass.async_block_till_done(wait_background_tasks=True)
            self.read.assert_awaited_once()
            self.read.return_value = trace()
            self.manager.async_update_entry(self.entry, options=self.options)
            await self.hass.async_block_till_done(wait_background_tasks=True)
            self.assertEqual((runtime.status, runtime.line), ("ready", LINE))
            self.assertEqual(self.read.await_count, 2)
            self.assertIsNone((await self.store.async_load())["since"])
            reload.assert_not_awaited()
            self.reader.assert_not_awaited()
        await self.unload_entry()

    async def test_failed_unload_keeps_running_then_shutdown_cancels_blocked_read(self):
        started = asyncio.Event()
        stopped = asyncio.Event()
        release = asyncio.Event()

        async def blocked(*args):
            started.set()
            try:
                await release.wait()
                return trace()
            finally:
                stopped.set()

        self.read.side_effect = blocked
        self.assertTrue(await enecess.async_setup_entry(self.hass, self.entry))
        await asyncio.wait_for(started.wait(), 1)
        runtime = self.entry.runtime_data.solar
        coordinator = self.entry.runtime_data.coordinator
        notify = Mock()
        self.addCleanup(coordinator.async_add_listener(notify))
        self.unload.side_effect = [False, True]
        self.assertFalse(await enecess.async_unload_entry(self.hass, self.entry))
        self.assertFalse(stopped.is_set())
        self.daily.return_value.assert_not_called()
        await asyncio.wait_for(self.unload_entry(), 1)
        self.assertTrue(stopped.is_set())
        self.daily.return_value.assert_called_once_with()
        release.set()
        await runtime.async_refresh()
        self.read.assert_awaited_once()
        await self.hass.async_block_till_done(wait_background_tasks=True)
        notify.assert_not_called()
        self.assertIsNone(await self.store.async_load())

    async def test_daily_publication_and_changed_retention_without_device_poll(self):
        notify = Mock()

        async def forward(entry, platforms):
            self.assertIsNotNone(entry.runtime_data.solar)
            self.read.assert_not_awaited()
            coordinator = entry.runtime_data.coordinator
            self.addCleanup(coordinator.async_add_listener(notify))
            self.reader.reset_mock()

        self.forward.side_effect = forward
        runtime = await self.start()
        self.forward.side_effect = None
        notify.assert_called_once_with()
        notify.reset_mock()
        self.read.return_value = [replace(p, actual_w=min(p.actual_w, 2700)) for p in trace()]
        self.daily.call_args.args[1](NOW)
        await self.hass.async_block_till_done(wait_background_tasks=True)
        self.assertEqual(self.read.await_count, 2)
        self.assertEqual(runtime.line, LINE)
        notify.assert_not_called()
        self.policy.return_value = Retention(3, False)
        self.read.return_value = None
        await runtime.async_refresh()
        self.assertIsNone(runtime.line)
        self.assertIsNone(runtime.updated_at)
        self.assertEqual(runtime.status, "unavailable")
        self.assertEqual(self.read.call_args.args[2], datetime(2026, 6, 1, 10, tzinfo=UTC))
        notify.assert_called_once_with()
        self.reader.assert_not_awaited()
        await self.unload_entry()
        self.policy.return_value = Retention(10, True)
        restored = await self.start()
        self.assertIsNone(restored.line)
        await self.unload_entry()

    async def test_unavailable_recorder_and_invalid_stored_models(self):
        await self.start()
        await self.unload_entry()
        good = await self.store.async_load()
        self.read.return_value = None
        for key, value in (
            ("period", "system"),
            ("effective_days", 14),
            ("valid_days", -1),
            ("valid_days", 2),
            ("slope", 0),
            ("offset_w", "invalid"),
            ("reference_w", 0),
            ("reference_w", float("inf")),
            ("error_w", -1),
            ("updated_at", "2026-02-31T10:00:00+00:00"),
            ("updated_at", "2026-06-04T10:00:00"),
            ("updated_at", "2026-06-05T10:00:00+00:00"),
        ):
            with self.subTest(key=key, value=value):
                await self.store.async_save({**good, key: value})
                runtime = await self.start()
                self.assertIsNone(runtime.line)
                self.assertIsNone(runtime.updated_at)
                await self.unload_entry()
        self.policy.return_value = None
        self.read.reset_mock()
        runtime = await self.start()
        self.assertEqual((runtime.status, runtime.line), ("unavailable", None))
        self.read.assert_not_awaited()
        await self.unload_entry()

    async def test_shutdown_on_setup_rollback_and_ha_stop(self):
        self.forward.side_effect = RuntimeError("fictional platform error")
        with self.assertRaises(RuntimeError):
            await enecess.async_setup_entry(self.hass, self.entry)
        self.assertIsNone(getattr(self.entry, "runtime_data", None))
        self.daily.assert_not_called()
        self.read.assert_not_awaited()
        self.forward.side_effect = None
        await self.start()
        await self.hass.async_stop(force=True)
        self.daily.return_value.assert_called_once_with()
        self.expiry.return_value.assert_called_once_with()

    async def test_only_eligible_auto_entries_load_history_and_storage(self):
        local = {**self.entry.data, "ecomain_firmware_version": 140}
        keys = ("solar_optimizable_power", "solar_baseline_power")
        legacy = {key: value for key, value in local.items() if key != "mode"}
        self.assertEqual(calibration_keys(legacy, self.options), keys)
        direct = {**self.options, "solar_calibration": {"mode": "direct"}}
        self.assertEqual(calibration_keys(local, direct), keys[:1])
        self.assertEqual(calibration_keys(self.entry.data, self.options), ())
        self.assertEqual(calibration_keys(self.entry.data, self.options, include_unsupported=True), keys)
        for data, options in (
            ({**local, "mode": "cloud"}, self.options),
            ({**local, "device_type": "ecoplug"}, self.options),
            (local, {**self.options, "ecomain_selected_slaves": []}),
            (local, {**self.options, "solar_measurement_types": ["solar_actual_power"]}),
            (local, {**self.options, "solar_measurement_types": ["solar_estimated_power"]}),
            (local, {"ecomain_selected_slaves": [4]}),
        ):
            self.assertEqual(calibration_keys(data, options, include_unsupported=True), ())
        with patch.object(solar, "Store") as storage:
            for options in (direct, {"ecomain_selected_slaves": [4]}):
                self.manager.async_update_entry(self.entry, options=options)
                self.assertIsNone(await self.start())
                await self.unload_entry()
            self.reader.side_effect = self.legacy_reader
            self.manager.async_update_entry(self.entry, options=self.options)
            self.assertIsNone(await self.start())
            await self.unload_entry()
            self.entry = self.make_entry("cloud")
            self.manager.async_update_entry(self.entry, options=self.options)
            self.assertIsNone(await self.start())
            await self.unload_entry()
            self.assertEqual(storage.mock_calls, [])
        self.policy.assert_not_called()
        self.read.assert_not_awaited()
