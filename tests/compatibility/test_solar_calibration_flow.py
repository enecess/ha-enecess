"""Verify native options flow, selector serialization and translated choices."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from homeassistant.helpers.data_entry_flow import FlowManagerResourceView
from homeassistant.util import dt as dt_util

from custom_components.enecess.config_flow import ConfigFlow
from custom_components.enecess.ecomain.solar import history
from custom_components.enecess.ecomain.solar.calibration import Calibration
from custom_components.enecess.ecomain.solar.model import CalibrationResult
import test_runtime as runtime_fixture


class SolarCalibrationFlowTests(runtime_fixture.RealHARuntimeFixture):
    def calibration_entry(self, **options):
        self.register_integration()
        self.hass.config.language = "en"
        entry = self.make_entry("local")
        entries = self.hass.config_entries
        entries.async_update_entry(
            entry,
            data={**entry.data, "ecomain_firmware_version": 140},
            options={"ecomain_selected_slaves": [4], **options},
        )
        self.enterContext(patch.object(dt_util, "DEFAULT_TIME_ZONE", ZoneInfo("Asia/Shanghai")))
        self.retention = self.enterContext(
            patch.object(history, "recorder_retention", return_value=history.Retention(10, True))
        )
        self.enterContext(
            patch("homeassistant.config_entries._async_get_flow_handler", AsyncMock(return_value=ConfigFlow))
        )
        self.enterContext(
            patch(
                "custom_components.enecess.flows.options.EnecessOptionsFlow._async_refresh_available_slaves",
                AsyncMock(return_value=None),
            )
        )
        return entry

    async def test_native_period_defaults(self):
        entry = self.calibration_entry()
        manager = self.hass.config_entries.options
        menu = await manager.async_init(entry.entry_id)
        flow_id = menu["flow_id"]
        view = FlowManagerResourceView(None)
        for days in (1, 2, 3, 5, 7, 10, 14, 30):
            with self.subTest(days=days):
                self.retention.return_value = history.Retention(days, True)
                page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
                period = view._prepare_result_json(page)["data_schema"][1]
                await manager.async_configure(flow_id, {"flow_action": "cancel"})
                choices = period["selector"]["select"]
                self.assertEqual(choices["mode"], "dropdown")
                self.assertEqual([item["value"] for item in choices["options"]],
                                 [str(n) for n in (3, 7, 14) if n < days] + ["system"])
                self.assertTrue(period.get("required"))
                self.assertEqual(period["default"], "14" if days > 14 else "system")
                self.assertEqual(page["description_placeholders"]["history"], "")
        await manager.async_configure(flow_id, {"extra_action": "cancel"})

    async def test_native_fixed_period_survives_retention_limit(self):
        entry = self.calibration_entry(solar_calibration={"mode": "auto", "period": "14"})
        manager = self.hass.config_entries.options
        view = FlowManagerResourceView(None)
        for cap in (14, 7):
            for days in (30, cap, 30):
                with self.subTest(cap=cap, days=days):
                    self.retention.return_value = history.Retention(days, True)
                    menu = await manager.async_init(entry.entry_id, context={"language": "zh-Hans"})
                    flow_id = menu["flow_id"]
                    page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
                    period = view._prepare_result_json(page)["data_schema"][1]
                    if days == cap:
                        self.assertFalse(period.get("required", False))
                        self.assertNotIn("default", period)
                        hint = page["description_placeholders"]["history"]
                        self.assertIn("14 天", hint)
                        self.assertEqual("最多" in hint, cap == 7)
                    else:
                        self.assertTrue(period.get("required"))
                        self.assertEqual(period["default"], "14")
                    await manager.async_configure(flow_id, {"flow_action": "save"})
                    result = await manager.async_configure(flow_id, {"extra_action": "finish"})
                    self.assertEqual(result["type"], "create_entry")
                    self.assertEqual(entry.options["solar_calibration"]["period"], "14")

    async def test_recorder_hint_is_distinct_from_read_failure(self):
        entry = self.calibration_entry(solar_calibration={"mode": "auto", "period": "system"})
        result = CalibrationResult(
            line=Calibration(0.9, 0), updated_at=datetime(2026, 12, 18, 6, 30, tzinfo=UTC),
            valid_days=8, period="system", effective_days=10, since=None,
            reference_w=6000, error_w=126,
        )
        active = SimpleNamespace(
            status="frozen", reason="history_unavailable", valid_days=8, effective_days=10,
            active_result=result,
        )
        entry.runtime_data = SimpleNamespace(solar=active)
        manager = self.hass.config_entries.options
        menu = await manager.async_init(entry.entry_id, context={"language": "zh-Hans"})
        flow_id = menu["flow_id"]

        async def read_status(policy):
            self.retention.return_value = policy
            page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
            await manager.async_configure(flow_id, {"flow_action": "cancel"})
            self.assertEqual(page["description_placeholders"]["history"], "")
            return page["description_placeholders"]["status"]

        missing = await read_status(None)
        self.assertEqual(missing.count("Recorder"), 1)
        self.assertIn("请启用 Recorder 后再使用自动校准。", missing)
        self.assertNotIn("无法读取", missing)
        failed = await read_status(history.Retention(10, True))
        self.assertEqual(failed.count("暂时无法读取功率历史。"), 1)
        self.assertNotIn("Recorder", failed)
        details = ("2026-12-18 14:30:00", "发电基准示例", "典型误差", "126 W")
        for status in (missing, failed):
            self.assertIn("暂时沿用上次校准结果。", status)
            self.assertIn("理论功率 6,000 W 时，基准功率 5,400 W", status)
            self.assertNotIn("固定偏差", status)
            self.assertNotIn("比例系数", status)
            for detail in details:
                self.assertIn(detail, status)

        active.status, active.reason = "learning", "downward_shift"
        active.active_result = None
        for policy in (history.Retention(10, True), None):
            with self.subTest(policy=policy):
                status = await read_status(policy)
                self.assertIn("恢复", status)
                self.assertEqual("Recorder" in status, policy is None)
                for detail in ("沿用", *details):
                    self.assertNotIn(detail, status)
        await manager.async_configure(flow_id, {"extra_action": "cancel"})

    async def test_native_clear_discards_suggested_datetime(self):
        original = {"mode": "auto", "period": "7", "since": "2026-12-18T06:30:00+00:00"}
        entry = self.calibration_entry(solar_calibration=original.copy())
        manager = self.hass.config_entries.options
        menu = await manager.async_init(entry.entry_id, context={"language": "zh-Hans"})
        flow_id = menu["flow_id"]
        self.assertIn("solar_calibration", menu["data_schema"].schema["extra_action"].config["options"])
        page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})

        view = FlowManagerResourceView(None)
        fields = view._prepare_result_json(page)["data_schema"]
        self.assertEqual([item["name"] for item in fields],
                         ["mode", "period", "since", "clear_since", "flow_action"])
        modes = fields[0]["selector"]["select"]["options"]
        self.assertEqual(modes, ["off", "direct", "auto", "manual"])
        self.assertTrue(fields[1].get("required"))
        self.assertEqual(fields[1]["default"], "7")
        self.assertEqual([item["label"] for item in fields[1]["selector"]["select"]["options"]],
                         ["3 天", "7 天", "10 天（系统最高）"])
        self.assertIn("datetime", fields[2]["selector"])
        self.assertNotIn("default", fields[2])
        self.assertEqual(fields[2]["description"]["suggested_value"], "2026-12-18 14:30:00")
        self.assertIn("boolean", fields[3]["selector"])
        self.assertIs(fields[3]["default"], False)
        self.assertEqual(fields[4]["selector"]["select"]["options"], ["save", "back", "cancel"])
        menu = await manager.async_configure(
            flow_id, {"since": fields[2]["description"]["suggested_value"], "clear_since": True,
                      "period": "system", "flow_action": "save"},
        )
        self.assertEqual(menu["step_id"], "ecomain_local_options")
        self.assertEqual(entry.options["solar_calibration"], original)

        page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        fields = view._prepare_result_json(page)["data_schema"]
        self.assertEqual(fields[1]["default"], "system")
        self.assertNotIn("default", fields[2])
        self.assertNotIn("suggested_value", fields[2].get("description", {}))
        self.assertIs(fields[3]["default"], False)
        await manager.async_configure(flow_id, {"flow_action": "cancel"})
        result = await manager.async_configure(flow_id, {"extra_action": "finish"})
        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(entry.options["solar_calibration"], {"mode": "auto", "period": "system"})

        self.hass.config.language = "de"
        menu = await manager.async_init(entry.entry_id)
        flow_id = menu["flow_id"]
        page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        fields = view._prepare_result_json(page)["data_schema"]
        self.assertNotIn("suggested_value", fields[2].get("description", {}))
        self.assertEqual(fields[1]["selector"]["select"]["options"][0]["label"], "3 Tage")
        await manager.async_configure(flow_id, {"since": "2026-12-20 07:30:27"})
        await manager.async_configure(flow_id, {"extra_action": "finish"})
        self.assertEqual(entry.options["solar_calibration"]["since"], "2026-12-19T23:30:27+00:00")
        self.mocks["read_holding_registers"].assert_not_called()
