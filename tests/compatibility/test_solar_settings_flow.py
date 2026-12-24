"""Validate commissioning schemas, numeric boundaries and navigation with real HA."""

from datetime import UTC, timedelta
from types import MethodType, SimpleNamespace
from unittest.mock import AsyncMock, patch
import json

from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType, InvalidData, section
from homeassistant.helpers.data_entry_flow import FlowManagerResourceView
from homeassistant.helpers.selector import NumberSelector, SelectSelectorMode
from homeassistant.util import dt as dt_util
import voluptuous as vol

from custom_components.enecess.clients.modbus import EnecessModbusClient
from custom_components.enecess.config_flow import ConfigFlow
from custom_components.enecess.ecomain.solar import history, runtime as solar
from custom_components.enecess.ecomain.solar.calibration import Calibration
from tests.test_ecomain_settings import Transport
from test_ecomain_solar import SolarClient
import test_runtime as runtime_fixture
from test_solar_calibration_runtime import AUTO, LINE, NOW, SAVED, trace

READ_REGISTERS = EnecessModbusClient.read_holding_registers


class SolarSettingsFlowTests(runtime_fixture.RealHARuntimeFixture):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.entry = self.make_entry("local", state=ConfigEntryState.NOT_LOADED)
        self.hass.config_entries.async_update_entry(
            self.entry,
            data={**self.entry.data, "ecomain_firmware_version": 140},
            options={
                "ecomain_selected_slaves": [1, 4],
                "measurement_types": [],
                "solar_measurement_types": ["solar_actual_power"],
            },
        )
        self.transport = Transport()
        self.transport.values[3009] = 140
        client = EnecessModbusClient("fictional.invalid", 502)
        client._client = self.transport
        # The shared fixture patches class reads; this transport owns the real boundary.
        client.read_holding_registers = MethodType(READ_REGISTERS, client)
        self.entry.runtime_data = SimpleNamespace(modbus_client=client)
        self.flow = ConfigFlow.async_get_options_flow(self.entry)
        self.flow.hass = self.hass
        self.flow.handler = self.entry.entry_id
        self.flow.context = {}
        self.flow._available_slaves = ["1", "2", "4"]

    def serialize(self, result):
        # Use the same schema conversion as HA's flow HTTP API in each release.
        return FlowManagerResourceView(None)._prepare_result_json(
            {**result, "type": FlowResultType.FORM}
        )["data_schema"]

    async def submit(self, result, **values):
        return await getattr(self.flow, "async_step_" + result["step_id"])(
            result["data_schema"](values)
        )

    async def open_local_options_with_manager(self, firmware):
        manager = self.hass.config_entries.options
        self.transport.values[3009] = firmware
        client = self.entry.runtime_data.modbus_client
        client._client = self.transport
        client.read_holding_registers = MethodType(READ_REGISTERS, client)

        async def register_values(address, count):
            if address == 3009:
                return SimpleNamespace(registers=[firmware])
            self.assertEqual(address, 3101)
            return SimpleNamespace(registers=[1, 1, 0, 1][:count])

        with (
            patch("homeassistant.config_entries._async_get_flow_handler", AsyncMock(return_value=ConfigFlow)),
            patch.object(EnecessModbusClient, "read_holding_registers", side_effect=register_values),
        ):
            menu = await manager.async_init(self.entry.entry_id)
        return manager, menu

    async def open_channel_with_manager(self, firmware, *, device="0"):
        self.hass.config_entries.async_update_entry(
            self.entry,
            options={**self.entry.options, "ecomain_selected_slaves": [1, 3, 4]},
        )
        manager, menu = await self.open_local_options_with_manager(firmware)
        offered = menu["data_schema"].schema["extra_action"].config["options"]
        self.assertIn("channel_configuration", offered)
        self.assertNotIn("channel_phases", offered)
        self.assertEqual("solar_configuration" in offered, firmware >= 140)
        flow_id = menu["flow_id"]
        picker = await manager.async_configure(flow_id, {"extra_action": "channel_configuration"})
        self.assertEqual(picker["step_id"], "channel_device")
        choices = picker["data_schema"].schema["channel_device"].config["options"]
        self.assertEqual(choices, ["0", "1"])
        editor = await manager.async_configure(flow_id, {"channel_device": device})
        self.assertEqual(editor["type"], FlowResultType.FORM, editor.get("reason"))
        self.addCleanup(manager.async_abort, flow_id)
        self.assertEqual(editor["step_id"], "channel_configuration")
        self.assertEqual(editor["errors"], {})
        return manager, editor

    async def start_calibrated_entry(self, *, since="2026-05-29T00:00:00+00:00"):
        self.register_integration()
        self.hass.config.components.add(self.entry.domain)
        entries = self.hass.config_entries
        entries.async_update_entry(
            self.entry,
            data={**self.entry.data, "ecomain_selected_slaves": [4]},
            options={
                "measurement_types": [],
                "solar_measurement_types": ["solar_estimated_power", "solar_actual_power"],
                "solar_calibration": {**AUTO, "since": since} if since else AUTO,
            },
        )
        self.mocks["read_holding_registers"].side_effect = SolarClient().read_holding_registers
        self.enterContext(patch.object(entries, "async_forward_entry_setups"))
        self.enterContext(patch.object(entries, "async_unload_platforms", return_value=True))
        self.reload = self.enterContext(
            patch.object(entries, "async_reload", wraps=entries.async_reload)
        )
        for module in (history, solar):
            self.enterContext(
                patch.object(module, "recorder_retention", return_value=history.Retention(10, True))
            )
        self.read = self.enterContext(patch.object(history, "async_read_samples", return_value=trace()))
        self.changed_at = NOW.astimezone(UTC).replace(microsecond=123456)
        self.enterContext(patch.object(dt_util, "DEFAULT_TIME_ZONE", UTC))
        self.clock = self.enterContext(patch.object(solar, "dt_util"))
        self.clock.now.return_value = self.clock.utcnow.return_value = self.changed_at
        self.enterContext(patch.object(solar, "async_track_point_in_utc_time"))
        self.assertTrue(await entries.async_setup(self.entry.entry_id))
        await self.hass.async_block_till_done(wait_background_tasks=True)
        runtime = self.entry.runtime_data.solar
        self.assertEqual(runtime.line, LINE)
        self.store = solar.calibration_store(self.hass, self.entry)
        return runtime

    async def finish_calibration(self, *drafts, interval="5"):
        manager, menu = await self.open_local_options_with_manager(140)
        flow_id = menu["flow_id"]
        for draft in drafts:
            page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
            if "mode" in draft:
                self.assertIn(draft["mode"], self.serialize(page)[0]["selector"]["select"]["options"])
            await manager.async_configure(flow_id, draft)
        await manager.async_configure(
            flow_id, {"extra_action": "finish", "local_update_interval": interval}
        )
        await self.hass.async_block_till_done(wait_background_tasks=True)
        return self.entry.runtime_data.solar

    async def test_save_pins_active_result_before_finish(self):
        auto = await self.start_calibrated_entry(since=None)
        entry = self.entry
        manager, menu = await self.open_local_options_with_manager(140)
        flow_id = menu["flow_id"]
        page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        modes = self.serialize(page)[0]["selector"]["select"]["options"]
        self.assertEqual(modes, ["off", "direct", "auto", "manual"])
        self.read.return_value = trace(0.9123456789, -91.23456789)
        await auto.async_refresh()
        at_save = auto.active_result
        self.assertNotEqual(at_save.line, LINE)
        self.read.reset_mock()
        menu = await manager.async_configure(flow_id, {"mode": "manual"})
        self.assertEqual(menu["step_id"], "ecomain_local_options")
        self.assertEqual(entry.options["solar_calibration"]["mode"], "auto")
        self.assertNotIn("manual_result", entry.options["solar_calibration"])
        self.read.assert_not_awaited()

        self.clock.now.return_value = self.clock.utcnow.return_value = self.changed_at + timedelta(hours=1)
        self.read.return_value = trace(1, 0)
        await auto.async_refresh()
        self.assertEqual(auto.active_result.line, Calibration(1, 0))
        self.assertNotEqual(auto.active_result.updated_at, at_save.updated_at)
        self.read.reset_mock()
        with patch.object(history, "recorder_retention", return_value=None):
            page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
            self.assertEqual(self.serialize(page)[0]["default"], "manual")
            status = page["description_placeholders"]["status"]
            self.assertIn("Automatic Calibration", status)
            self.assertIn("Baseline Power is 4,000 W", status)
            await manager.async_configure(flow_id, {"flow_action": "save"})
            self.assertEqual(entry.options["solar_calibration"]["mode"], "auto")
            await manager.async_configure(flow_id, {"extra_action": "finish"})
            await self.hass.async_block_till_done(wait_background_tasks=True)
            manual = entry.runtime_data.solar
            self.assertEqual(manual.active_result, at_save)
            self.assertEqual(manual.active_result.updated_at, at_save.updated_at)
            self.assertEqual(entry.options["solar_calibration"], {
                "mode": "manual", "period": "7", "manual_result": at_save.as_dict(),
            })
            manager, menu = await self.open_local_options_with_manager(140)
            flow_id = menu["flow_id"]
            page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
            status = page["description_placeholders"]["status"]
            self.assertIn("Manual Calibration", status)
            self.assertIn("Baseline Power is 3,558 W", status)
            self.assertNotIn("Recorder", status)
            await manager.async_configure(flow_id, {"flow_action": "cancel"})
            await manager.async_configure(flow_id, {"extra_action": "cancel"})
        self.read.assert_not_awaited()

    async def test_manual_restore_priority(self):
        auto = await self.start_calibrated_entry(since=None)
        accepted = auto.active_result
        self.read.return_value = []
        await auto.async_refresh()
        self.assertEqual(auto.status, "frozen")
        self.read.reset_mock()
        with patch.object(history, "recorder_retention", return_value=None):
            manual = await self.finish_calibration({"mode": "manual"})
            self.assertEqual(manual.active_result, accepted)
            self.assertEqual(manual.active_result.valid_days, 3)
            for mode in ("direct", "off"):
                with self.subTest(mode=mode):
                    self.assertIsNone(await self.finish_calibration({"mode": mode}))
                    manual = await self.finish_calibration({"mode": "manual"})
                    self.assertEqual(manual.active_result, accepted)
        self.read.assert_not_awaited()

        self.read.return_value = trace(1, 0)
        auto = await self.finish_calibration({"mode": "auto"})
        self.assertNotEqual(auto.active_result, accepted)
        self.clock.now.return_value = self.clock.utcnow.return_value = self.changed_at + timedelta(days=8)
        self.read.return_value = []
        await auto.async_refresh()
        self.assertIsNone(auto.active_result)
        manual = await self.finish_calibration({"mode": "manual"})
        self.assertEqual(manual.active_result, accepted)

    async def test_expired_auto_without_a_manual_result_stays_pending(self):
        auto = await self.start_calibrated_entry(since=None)
        self.clock.now.return_value = self.clock.utcnow.return_value = self.changed_at + timedelta(days=8)
        self.read.return_value = []
        await auto.async_refresh()
        self.assertIsNone(auto.active_result)
        self.read.reset_mock()
        manual = await self.finish_calibration({"mode": "manual"})
        self.assertEqual((manual.status, manual.active_result), ("pending", None))
        self.assertEqual(self.entry.options["solar_calibration"], {"mode": "manual", "period": "7"})
        self.read.assert_not_awaited()

    async def test_manual_history_limits_apply_to_next_fit(self):
        auto = await self.start_calibrated_entry(since=None)
        at_save = auto.active_result
        self.read.reset_mock()
        manual = await self.finish_calibration({"mode": "manual", "period": "3"})
        self.read.assert_not_awaited()
        self.assertEqual(manual.active_result, at_save)
        self.assertEqual(manual.active_result.period, "7")
        self.assertEqual(self.entry.options["solar_calibration"]["period"], "3")
        self.assertIsNone(await self.store.async_load())
        resumed_auto = await self.finish_calibration({"mode": "auto"})
        self.assertEqual(resumed_auto.effective_days, 3)
        self.assertEqual(self.entry.options["solar_calibration"]["manual_result"], at_save.as_dict())
        self.read.assert_awaited_once()

    async def test_verified_change_in_direct_prevents_restoring_old_auto_fit(self):
        await self.start_calibrated_entry(since=None)
        self.assertIsNone(await self.finish_calibration({"mode": "direct"}))
        self.assertIsNotNone(await self.store.async_load())
        manager, menu = await self.open_local_options_with_manager(140)
        flow_id = menu["flow_id"]
        await manager.async_configure(flow_id, {"extra_action": "solar_configuration"})
        with patch.object(dt_util, "utcnow", return_value=self.changed_at):
            await manager.async_configure(flow_id, {"capacity": 2500})
        await manager.async_configure(flow_id, {"extra_action": "cancel"})
        await self.hass.async_block_till_done(wait_background_tasks=True)
        self.assertEqual(self.entry.options["solar_calibration"], {
            "mode": "direct", "period": "7", "since": self.changed_at.isoformat()
        })
        self.reload.assert_awaited_once_with(self.entry.entry_id)
        self.read.assert_awaited_once()
        self.assertIsNone(await self.store.async_load())

        self.read.return_value = []
        restored = await self.finish_calibration({**AUTO, "clear_since": True})
        self.assertEqual(self.entry.options["solar_calibration"], AUTO)
        self.assertEqual((restored.status, restored.line), ("learning", None))

    async def test_changed_draft_applied_with_mode_switch_allows_lower_fit(self):
        await self.start_calibrated_entry(since=None)
        await self.finish_calibration(
            {"period": "3", "since": "2026-06-01 00:00:00"}, {"mode": "direct"}
        )
        self.assertIsNone(self.entry.runtime_data.solar)
        self.assertEqual(self.entry.options["solar_calibration"], {
            "mode": "direct", "period": "3", "since": "2026-06-01T00:00:00+00:00"
        })
        self.read.assert_awaited_once()
        self.assertIsNone(await self.store.async_load())

        self.read.return_value = trace(0.7, 300)
        restored = await self.finish_calibration({**AUTO, "clear_since": True})
        self.assertEqual(self.entry.options["solar_calibration"], AUTO)
        self.assertEqual((restored.status, restored.line), ("ready", Calibration(0.7, 300)))

    async def test_auto_reload_preserves_only_an_unchanged_scope(self):
        await self.start_calibrated_entry(since=None)
        self.read.return_value = []
        restored = await self.finish_calibration(interval="10")
        self.assertEqual((restored.status, restored.line), ("frozen", LINE))
        self.read.return_value = trace(0.7, 300)
        updated = await self.finish_calibration({"period": "3"}, interval="30")
        self.assertEqual((updated.status, updated.line), ("ready", Calibration(0.7, 300)))
        self.assertEqual(self.read.await_count, 3)
        self.assertEqual(self.reload.await_count, 2)

    async def test_verified_change_survives_cancel_without_other_drafts(self):
        runtime = await self.start_calibrated_entry()
        manager, menu = await self.open_local_options_with_manager(140)
        flow_id = menu["flow_id"]
        original = dict(self.entry.options)
        await manager.async_configure(
            flow_id, {"extra_action": "solar_calibration", "local_update_interval": "10"}
        )
        await manager.async_configure(flow_id, {"period": "3", "since": "2026-06-01 00:00:00"})
        await manager.async_configure(flow_id, {"extra_action": "solar_configuration"})
        await manager.async_configure(flow_id, {"flow_action": "save"})
        self.assertEqual(self.entry.options, original)
        await manager.async_configure(flow_id, {"extra_action": "solar_configuration"})
        self.transport.fail_writes.add(5000)
        editor = await manager.async_configure(flow_id, {"capacity": 2500})
        self.assertEqual(editor["errors"], {"capacity": "settings_write_failed"})
        self.assertEqual(self.entry.options, original)
        self.assertEqual(runtime.line, LINE)
        self.transport.fail_writes.clear()
        with patch.object(dt_util, "utcnow", return_value=self.changed_at):
            menu = await manager.async_configure(flow_id, {"flow_action": "save"})
        self.assertEqual(self.transport.values[5000], 2500)
        self.assertEqual(menu["data_schema"]({})["local_update_interval"], "10")
        await self.hass.async_block_till_done(wait_background_tasks=True)
        self.assertEqual(self.entry.options["solar_calibration"]["since"], self.changed_at.isoformat())
        self.assertIsNone(runtime.line)
        self.assertIs(self.entry.runtime_data.solar, runtime)
        self.reload.assert_not_awaited()
        page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        fields = self.serialize(page)
        self.assertEqual(fields[1]["default"], "3")
        self.assertEqual(fields[2]["description"]["suggested_value"], "2026-06-04 10:00:00")
        await manager.async_configure(flow_id, {"flow_action": "cancel"})
        result = await manager.async_configure(flow_id, {"extra_action": "cancel"})
        self.assertEqual(result["type"], FlowResultType.ABORT)
        self.assertEqual(
            self.entry.options,
            {**original, "solar_calibration": {
                "mode": "auto", "period": "7", "since": self.changed_at.isoformat()
            }},
        )

    async def test_partial_save_survives_page_cancel_and_native_finish_then_clear(self):
        runtime = await self.start_calibrated_entry()
        manager, menu = await self.open_local_options_with_manager(140)
        flow_id = menu["flow_id"]
        self.transport.fail_writes.add(5000)
        await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        await manager.async_configure(flow_id, {"period": "3", "since": "2026-05-29 00:00:00"})
        await manager.async_configure(flow_id, {"extra_action": "solar_configuration"})
        with patch.object(dt_util, "utcnow", return_value=self.changed_at):
            editor = await manager.async_configure(
                flow_id, {"capacity": 2000, "inverter_channels_0": ["1"]}
            )
        self.assertEqual(editor["errors"], {"capacity": "settings_write_failed"})
        self.assertEqual(self.transport.values[2200], 1)
        self.assertEqual(self.entry.options["solar_calibration"]["period"], "7")
        self.assertEqual(self.entry.options["solar_calibration"]["since"], self.changed_at.isoformat())
        await manager.async_configure(flow_id, {"flow_action": "cancel"})
        page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        fields = self.serialize(page)
        self.assertEqual(fields[1]["default"], "3")
        suggested = fields[2]["description"]["suggested_value"]
        self.assertEqual(suggested, "2026-06-04 10:00:00")
        await manager.async_configure(flow_id, {"since": suggested})
        await manager.async_configure(flow_id, {"extra_action": "finish"})
        await self.hass.async_block_till_done(wait_background_tasks=True)
        self.assertEqual(self.entry.options["solar_calibration"], {
            "mode": "auto", "period": "3", "since": self.changed_at.isoformat()
        })
        self.assertEqual(self.entry.options["ecomain_selected_slaves"], [4])
        self.assertEqual(self.entry.options["extra_entities"], [])
        self.assertEqual((runtime.effective_days, runtime.line), (3, None))
        self.read.assert_awaited_once()
        self.reload.assert_not_awaited()

        manager, menu = await self.open_local_options_with_manager(140)
        flow_id = menu["flow_id"]
        await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        await manager.async_configure(flow_id, {"since": suggested, "clear_since": True})
        await manager.async_configure(flow_id, {"extra_action": "finish"})
        await self.hass.async_block_till_done(wait_background_tasks=True)
        self.assertNotIn("since", self.entry.options["solar_calibration"])
        self.assertIs(self.entry.runtime_data.solar, runtime)
        self.assertEqual(runtime.line, LINE)
        self.assertEqual(self.read.await_count, 2)
        self.reload.assert_not_awaited()

    async def test_manual_partial_save_cancel_clear_and_recalibrate(self):
        await self.start_calibrated_entry(since=None)
        manual = await self.finish_calibration({"mode": "manual"})
        before = self.entry.options["solar_calibration"]
        self.read.reset_mock()
        manager, menu = await self.open_local_options_with_manager(140)
        flow_id = menu["flow_id"]
        await manager.async_configure(flow_id, {"extra_action": "solar_configuration"})
        self.transport.commands.clear()
        self.transport.fail_writes.add(5000)
        with patch.object(dt_util, "utcnow", return_value=self.changed_at):
            editor = await manager.async_configure(
                flow_id, {"capacity": 2000, "inverter_channels_0": ["1"]}
            )
        self.assertEqual(editor["errors"], {"capacity": "settings_write_failed"})
        self.assertEqual(self.transport.values[2200], 1)
        commands = self.transport.commands
        self.assertEqual(commands[:2], [
            ("read", 3009, 1, 255), ("read", 5000, 3, 255),
        ])
        # Voluptuous can insert default inverter fields in any order.
        self.assertCountEqual(commands[2:5], [
            ("read", 2200, 10, 255), ("read", 2210, 10, 255), ("read", 2220, 10, 255),
        ])
        self.assertEqual(commands[5:], [
            ("write_multiple", 5000, [2000, 0], 255),
            ("write", 2200, 1, 255), ("read", 2200, 1, 255),
        ])
        after_write = self.entry.options["solar_calibration"]
        self.assertEqual(after_write["since"], self.changed_at.isoformat())
        self.assertTrue(after_write.get("needs_recalibration"))
        self.assertEqual(after_write["manual_result"], before["manual_result"])
        await manager.async_configure(flow_id, {"flow_action": "cancel"})
        await manager.async_configure(flow_id, {"extra_action": "cancel"})
        await self.hass.async_block_till_done(wait_background_tasks=True)
        self.assertEqual(manual.line, LINE)
        self.assertTrue(await self.reload(self.entry.entry_id))
        self.assertEqual(self.entry.options["solar_calibration"], after_write)
        restored = await self.finish_calibration({"clear_since": True})
        after_clear = self.entry.options["solar_calibration"]
        self.assertEqual(after_clear["manual_result"], before["manual_result"])
        self.assertNotIn("since", after_clear)
        self.assertTrue(after_clear["needs_recalibration"])
        self.assertEqual(restored.line, LINE)
        self.read.assert_not_awaited()

        self.hass.config.language = "zh-Hans"
        manager, menu = await self.open_local_options_with_manager(140)
        flow_id = menu["flow_id"]
        page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        status = page["description_placeholders"]["status"]
        self.assertIn("安装参数已变更，建议重新校准。", status)
        self.read.return_value = trace(1, 0)
        preview = await manager.async_configure(flow_id, {"flow_action": "run_calibration"})
        self.assertEqual(preview["step_id"], "solar_calibration_result")
        await manager.async_configure(flow_id, {"flow_action": "use_result"})
        self.assertEqual(self.entry.options["solar_calibration"], after_clear)
        await manager.async_configure(flow_id, {"extra_action": "finish"})
        await self.hass.async_block_till_done(wait_background_tasks=True)
        after_adoption = self.entry.options["solar_calibration"]
        self.assertFalse(after_adoption.get("needs_recalibration", False))
        self.assertEqual(restored.line, Calibration(1, 0))
        self.read.assert_awaited_once()

    async def test_only_verified_changes_warn(self):
        options = {
            **self.entry.options,
            "solar_measurement_types": ["solar_estimated_power", "solar_actual_power"],
            "solar_calibration": {"mode": "manual", "manual_result": SAVED},
        }
        for values, failed, warn in (
            ({"capacity": 0}, False, False),
            ({"capacity": 2000}, True, False),
            ({"channel_1": {"phase": "L2", "transformer": "100"}}, False, False),
            ({"temperature_coefficient": -0.4}, False, True),
            ({"capacity": 2000}, False, True),
        ):
            with self.subTest(values=values, failed=failed):
                self.hass.config_entries.async_update_entry(self.entry, options=options)
                self.transport = Transport()
                manager, menu = await self.open_local_options_with_manager(140)
                flow_id = menu["flow_id"]
                if "channel_1" in values:
                    await manager.async_configure(flow_id, {"extra_action": "channel_configuration"})
                    await manager.async_configure(flow_id, {"channel_device": "0"})
                else:
                    await manager.async_configure(flow_id, {"extra_action": "solar_configuration"})
                if failed:
                    self.transport.fail_writes.add(5000)
                result = await manager.async_configure(flow_id, values)
                if failed:
                    self.assertEqual(result["errors"], {"capacity": "settings_write_failed"})
                    await manager.async_configure(flow_id, {"flow_action": "cancel"})
                else:
                    self.assertEqual(result["step_id"], "ecomain_local_options")
                changed = self.entry.options["solar_calibration"]
                self.assertEqual(changed.get("needs_recalibration", False), warn)
                self.assertEqual("since" in changed, warn)
                self.assertEqual(changed["manual_result"], SAVED)
                finished = await manager.async_configure(flow_id, {"extra_action": "finish"})
                self.assertEqual(finished["data"]["solar_calibration"], changed)

    async def test_verified_change_flags_a_staged_result_without_committing_it(self):
        auto = await self.start_calibrated_entry(since=None)
        selected = auto.active_result.as_dict()
        manager, menu = await self.open_local_options_with_manager(140)
        flow_id = menu["flow_id"]
        await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        await manager.async_configure(flow_id, {"mode": "manual", "period": "3"})
        await manager.async_configure(flow_id, {"extra_action": "solar_configuration"})
        self.transport.fail_writes.add(2200)
        with patch.object(dt_util, "utcnow", return_value=self.changed_at):
            editor = await manager.async_configure(
                flow_id, {"capacity": 2000, "inverter_channels_0": ["1"]}
            )
        self.assertEqual(editor["errors"], {"inverter_channels_0": "settings_write_failed"})
        self.assertEqual(self.entry.options["solar_calibration"], {
            **AUTO, "since": self.changed_at.isoformat(),
        })
        await manager.async_configure(flow_id, {"flow_action": "cancel"})
        await manager.async_configure(flow_id, {"extra_action": "finish"})
        await self.hass.async_block_till_done(wait_background_tasks=True)
        self.assertEqual(self.entry.options["solar_calibration"], {
            "mode": "manual", "period": "3", "since": self.changed_at.isoformat(),
            "manual_result": selected, "needs_recalibration": True,
        })
        self.assertEqual(self.entry.runtime_data.solar.line, LINE)
        self.read.assert_awaited_once()

    async def test_real_manager_legacy_local_entry_can_save_phase(self):
        data = dict(self.entry.data)
        del data["mode"]
        self.hass.config_entries.async_update_entry(
            self.entry, data=data
        )
        self.transport.values[2010] = 2
        manager, editor = await self.open_channel_with_manager(139, device="1")
        self.assertEqual(editor["description_placeholders"]["device"], "ecoSub 1")
        first_channel = self.serialize(editor)[0]
        self.assertEqual(first_channel["default"], {"phase": "L3"})
        self.assertEqual([item["name"] for item in first_channel["schema"]], ["phase"])

        result = await manager.async_configure(
            editor["flow_id"], {"channel_1": {"phase": "L2"}, "flow_action": "save"}
        )
        self.assertEqual(result["step_id"], "ecomain_local_options")
        self.assertEqual(self.transport.values[2010], 1)
        self.assertFalse(
            any(2043 <= command[1] <= 2082 for command in self.transport.commands)
        )

    async def test_real_manager_legacy_local_entry_can_save_solar_settings(self):
        data = dict(self.entry.data)
        del data["mode"]
        self.hass.config_entries.async_update_entry(
            self.entry, data=data
        )
        self.transport.values[5000] = 1250
        manager, menu = await self.open_local_options_with_manager(140)
        self.assertIn(
            "solar_configuration",
            menu["data_schema"].schema["extra_action"].config["options"],
        )
        flow_id = menu["flow_id"]
        editor = await manager.async_configure(flow_id, {"extra_action": "solar_configuration"})
        self.assertEqual(editor["type"], FlowResultType.FORM, editor.get("reason"))
        self.addCleanup(manager.async_abort, flow_id)
        self.assertEqual(editor["step_id"], "solar_configuration")
        self.assertEqual(editor["errors"], {})
        self.assertEqual(editor["data_schema"]({})["capacity"], 1250)

        result = await manager.async_configure(
            flow_id, {"capacity": 2500, "flow_action": "save"}
        )
        self.assertEqual(result["step_id"], "ecomain_local_options")
        self.assertEqual(self.transport.values[5000], 2500)

    async def test_cloud_entry_cannot_open_either_commissioning_editor(self):
        self.hass.config_entries.async_update_entry(
            self.entry, data={**self.entry.data, "mode": "cloud"}
        )
        manager = self.hass.config_entries.options
        with (
            patch(
                "homeassistant.config_entries._async_get_flow_handler",
                AsyncMock(return_value=ConfigFlow),
            ),
            patch.object(EnecessModbusClient, "read_holding_registers") as read_registers,
        ):
            menu = await manager.async_init(self.entry.entry_id)
            self.addCleanup(manager.async_abort, menu["flow_id"])
            actions = menu["data_schema"].schema["extra_action"].config["options"]
            for action in ("channel_configuration", "solar_configuration"):
                with self.subTest(action=action):
                    self.assertNotIn(action, actions)
                    with self.assertRaises(InvalidData):
                        await manager.async_configure(
                            menu["flow_id"], {"extra_action": action}
                        )
                    result = await getattr(self.flow, f"async_step_{action}")()
                    self.assertEqual(result["type"], FlowResultType.ABORT)
                    self.assertEqual(result["reason"], "settings_unavailable")
            read_registers.assert_not_called()
        self.assertEqual(self.transport.commands, [])

    async def test_real_manager_accepts_incomplete_channel_navigation(self):
        self.transport.values.update({2000: 3, 2002: 3, 2043: 0, 2044: 0})
        manager, editor = await self.open_channel_with_manager(140)
        flow_id = editor["flow_id"]
        for action, step in (("back", "channel_device"), ("cancel", "ecomain_local_options")):
            channels = [
                field for field in self.serialize(editor)
                if field.get("type") == "expandable"
            ]
            for channel, defaults in zip(
                channels[:4],
                ({}, {"phase": "L1"}, {"transformer": "30"}, {"phase": "L1", "transformer": "30"}),
                strict=True,
            ):
                self.assertEqual(channel["default"], defaults)
                for control in channel["schema"]:
                    has_value = control["name"] in defaults
                    self.assertEqual(control["required"], has_value)
                    self.assertEqual("default" in control, has_value)
            self.transport.commands.clear()
            result = await manager.async_configure(
                flow_id,
                {
                    "channel_1": {},
                    "channel_2": {"phase": "L1"},
                    "channel_3": {"transformer": "30"},
                    "flow_action": action,
                },
            )
            self.assertEqual(result["step_id"], step)
            self.assertEqual(self.transport.commands, [])
            if action == "back":
                editor = await manager.async_configure(flow_id, {"channel_device": "0"})

    async def test_real_manager_rejects_incomplete_channel_save_before_io(self):
        self.transport.values[2043] = 0
        manager, editor = await self.open_channel_with_manager(140)
        self.transport.commands.clear()
        result = await manager.async_configure(
            editor["flow_id"], {"channel_1": {"phase": "L2"}, "flow_action": "save"}
        )
        self.assertEqual(result["step_id"], "channel_configuration")
        self.assertEqual(result["errors"], {"channel_1": "invalid_input"})
        channel = self.serialize(result)[0]
        self.assertEqual(channel["default"], {"phase": "L2"})
        self.assertTrue(channel["schema"][0]["required"])
        self.assertFalse(channel["schema"][1]["required"])
        with self.assertRaises(InvalidData):
            await manager.async_configure(
                editor["flow_id"],
                {"channel_1": {"phase": "L2", "transformer": "60"}, "flow_action": "save"},
            )
        self.assertEqual(self.transport.commands, [])
        result = await manager.async_configure(
            editor["flow_id"],
            {"channel_1": {"phase": "L2", "transformer": "100"}, "flow_action": "save"},
        )
        self.assertEqual(result["step_id"], "ecomain_local_options")
        self.assertEqual((self.transport.values[2000], self.transport.values[2043]), (1, 100))

    async def test_real_manager_serializes_fields_for_confirmed_firmware(self):
        for firmware, defaults in (
            (139, {"phase": "L1"}),
            (140, {"phase": "L1", "transformer": "30"}),
            (141, {"phase": "L1", "transformer": "30"}),
        ):
            with self.subTest(firmware=firmware):
                manager, editor = await self.open_channel_with_manager(firmware)
                channels = [
                    item for item in self.serialize(editor)
                    if item["name"].startswith("channel_")
                ]
                self.assertEqual(len(channels), 10)
                for channel in channels:
                    self.assertEqual(channel["default"], defaults)
                    self.assertEqual(
                        [field["name"] for field in channel["schema"]], list(defaults)
                    )
                    self.assertTrue(all(control["required"] for control in channel["schema"]))
                self.transport.commands.clear()
                result = await manager.async_configure(
                    editor["flow_id"], {"channel_1": defaults, "flow_action": "cancel"}
                )
                self.assertEqual(result["step_id"], "ecomain_local_options")
                self.assertEqual(self.transport.commands, [])

    async def test_native_channel_sections_serialize_validate_and_keep_back_drafts(
        self,
    ):
        self.transport.values.update({2000: 2, 2043: 100})
        result = await self.flow._show_options_menu()
        result = await self.submit(result, extra_action="channel_configuration")
        result = await self.submit(result, channel_device="0")
        fields = {
            str(key): value for key, value in result["data_schema"].schema.items()
        }
        self.assertEqual(
            sum(isinstance(value, section) for value in fields.values()), 10
        )
        serialized = self.serialize(result)
        channels = [item for item in serialized if item["name"].startswith("channel_")]
        self.assertEqual(len(channels), 10)
        for item in channels:
            self.assertEqual(
                item["default"],
                {"phase": "L3", "transformer": "100"}
                if item["name"] == "channel_1"
                else {"phase": "L1", "transformer": "30"},
            )
            self.assertEqual(item["type"], "expandable")
            self.assertFalse(item["expanded"])
            self.assertTrue(item["required"])
            self.assertTrue(all(control["required"] for control in item["schema"]))
            self.assertEqual(
                [control["name"] for control in item["schema"]],
                ["phase", "transformer"],
            )
            self.assertEqual(
                item["schema"][0]["selector"]["select"]["mode"],
                SelectSelectorMode.DROPDOWN,
            )
        self.transport.commands.clear()
        result = await self.submit(
            result, channel_1={"phase": "L2", "transformer": "30"}, flow_action="back"
        )
        self.assertEqual(self.transport.commands, [])
        result = await self.submit(result, channel_device="0")
        self.assertEqual(
            result["data_schema"]({})["channel_1"],
            {"phase": "L2", "transformer": "30"},
        )
        self.assertEqual(
            self.serialize(result)[0]["default"], {"phase": "L2", "transformer": "30"}
        )
        result = await self.submit(result, flow_action="back")
        result = await self.submit(result, channel_device="1")
        serialized = self.serialize(result)
        self.assertEqual(
            sum(item.get("type") == "expandable" for item in serialized), 10
        )
        self.assertEqual(
            result["data_schema"]({})["channel_1"], {"phase": "L1", "transformer": "30"}
        )
        self.assertEqual(
            serialized[0]["default"], {"phase": "L1", "transformer": "30"}
        )
        self.transport.commands.clear()
        result = await self.submit(result, flow_action="cancel")
        self.assertEqual(result["step_id"], "ecomain_local_options")
        self.assertEqual(self.transport.commands, [])

    async def test_blank_and_null_native_channel_choices_fail_without_io(self):
        result = await self.flow._show_options_menu()
        result = await self.submit(result, extra_action="channel_configuration")
        result = await self.submit(result, channel_device="0")
        for field in ("phase", "transformer"):
            for value in ("", None):
                with self.subTest(field=field, value=value):
                    self.transport.commands.clear()
                    values = {
                        "channel_1": {
                            "phase": "L3", "transformer": "100", field: value
                        }
                    }
                    with self.assertRaises(vol.Invalid):
                        result["data_schema"](values)
                    result = await self.flow.async_step_channel_configuration(values)
                    self.assertEqual(result["errors"], {"channel_1": "invalid_input"})
                    self.assertEqual(self.transport.commands, [])
                    self.assertEqual(
                        self.serialize(result)[0]["default"],
                        {"transformer": "100"}
                        if field == "phase"
                        else {"phase": "L3"},
                    )

    async def test_real_numeric_selectors_convert_integral_capacity_and_validate_precision_before_io(
        self,
    ):
        result = await self.flow._show_options_menu()
        result = await self.submit(result, extra_action="solar_configuration")
        fields = {
            str(key): value for key, value in result["data_schema"].schema.items()
        }
        self.assertIsInstance(fields["capacity"], NumberSelector)
        self.assertIsInstance(fields["temperature_coefficient"], NumberSelector)
        serialized = self.serialize(result)
        self.assertEqual(
            serialized[0]["selector"]["number"]["unit_of_measurement"], "W"
        )
        self.assertEqual(
            serialized[1]["selector"]["number"]["unit_of_measurement"], "%/°C"
        )
        self.assertIsInstance(
            result["data_schema"]({"capacity": 123})["capacity"], float
        )
        for field, value in [
            ("capacity", 0.5),
            ("capacity", float("nan")),
            ("temperature_coefficient", -0.4001),
            ("temperature_coefficient", float("nan")),
        ]:
            with self.subTest(field=field, value=value):
                self.transport.commands.clear()
                result = await self.submit(
                    result,
                    **{"capacity": 0, "temperature_coefficient": 0, field: value},
                )
                self.assertEqual(result["errors"], {field: "invalid_input"})
                self.assertEqual(self.transport.commands, [])
                json.dumps(
                    self.serialize(result),
                    allow_nan=False,
                )
        result = await self.submit(
            result,
            capacity=4294967295,
            temperature_coefficient=-32.768,
            inverter_channels_0=["1"],
            inverter_channels_2=["10"],
        )
        self.assertEqual(result["step_id"], "ecomain_local_options")
        self.assertEqual(
            [
                self.transport.values[address]
                for address in (5000, 5001, 5002, 2200, 2229)
            ],
            [65535, 65535, 32768, 1, 1],
        )
        self.assertFalse(any(2100 <= c[1] <= 2139 for c in self.transport.commands))
        self.assertEqual(
            [c for c in self.transport.commands if 2200 <= c[1] <= 2239],
            [
                ("read", 2200, 10, 255),
                ("read", 2220, 10, 255),
                ("read", 2210, 10, 255),
                ("write", 2200, 1, 255),
                ("read", 2200, 1, 255),
                ("write", 2229, 1, 255),
                ("read", 2229, 1, 255),
            ],
        )

    async def test_unsigned_capacity_round_trips_through_native_form_and_readback(self):
        for capacity, words in [
            (2147483648, [0, 0x8000]),
            (4294967295, [0xFFFF, 0xFFFF]),
            (0, [0, 0]),
        ]:
            with self.subTest(capacity=capacity):
                result = await self.flow._show_options_menu()
                result = await self.submit(result, extra_action="solar_configuration")
                result = await self.flow.async_step_solar_configuration(
                    {"capacity": capacity, "temperature_coefficient": 0}
                )
                self.assertEqual(result["step_id"], "ecomain_local_options")
                self.assertEqual(
                    [self.transport.values[5000], self.transport.values[5001]], words
                )
                result = await self.submit(result, extra_action="solar_configuration")
                self.assertEqual(result["data_schema"]({})["capacity"], capacity)
                result = await self.submit(result, flow_action="cancel")

    async def test_invalid_capacity_is_rejected_before_io_by_native_form(self):
        result = await self.flow._show_options_menu()
        result = await self.submit(result, extra_action="solar_configuration")
        for capacity in [-1, 0.5, True, 4294967296]:
            with self.subTest(capacity=capacity):
                self.transport.commands.clear()
                result = await self.flow.async_step_solar_configuration(
                    {"capacity": capacity, "temperature_coefficient": 0}
                )
                self.assertEqual(result["errors"], {"capacity": "invalid_input"})
                self.assertEqual(self.transport.commands, [])

    async def test_native_section_error_addresses_visible_parent_and_save_requires_unknown_choice(
        self,
    ):
        self.transport.values[2043] = 0
        result = await self.flow._show_options_menu()
        result = await self.submit(result, extra_action="channel_configuration")
        result = await self.submit(result, channel_device="0")
        self.assertEqual(self.serialize(result)[0]["default"], {"phase": "L1"})
        self.assertEqual(result["data_schema"]({})["channel_1"], {"phase": "L1"})
        self.transport.commands.clear()
        result = await self.flow.async_step_channel_configuration({})
        self.assertEqual(result["errors"], {"channel_1": "invalid_input"})
        self.assertEqual(self.transport.commands, [])
        self.transport.ignore_writes.add(2043)
        result = await self.submit(
            result, channel_1={"phase": "L1", "transformer": "100"}
        )
        self.assertEqual(
            result["errors"], {"channel_1": "settings_transformer_verify_failed"}
        )
        serialized = self.serialize(result)
        self.assertTrue(set(result["errors"]) <= {item["name"] for item in serialized})
        self.transport.commands.clear()
        result = await self.submit(result, flow_action="cancel")
        self.assertEqual(result["step_id"], "ecomain_local_options")
        self.assertEqual(self.transport.commands, [])
