"""Verify native options flow, selector serialization and translated choices."""

from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from homeassistant.components.frontend.storage import async_user_store
from homeassistant.components.http.const import KEY_HASS_USER
from homeassistant.helpers.data_entry_flow import FlowManagerResourceView
from homeassistant.helpers.http import current_request
from homeassistant.util import dt as dt_util

from custom_components.enecess.config_flow import ConfigFlow
from custom_components.enecess.ecomain.solar import history
from custom_components.enecess.ecomain.solar.calibration import Calibration
from custom_components.enecess.ecomain.solar.model import CalibrationResult
from custom_components.enecess.flows.ecomain import calibration as editor
import test_runtime as runtime_fixture
from test_solar_calibration_runtime import trace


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

    def frontend_request(self, user_id, browser):
        request = SimpleNamespace(
            get={KEY_HASS_USER: SimpleNamespace(id=user_id)}.get,
            headers={"Accept-Language": browser},
        )
        self.addCleanup(current_request.reset, current_request.set(request))

    async def test_frontend_profile_language_applies_to_status_history_and_preview(self):
        entry = self.calibration_entry(solar_calibration={"mode": "auto", "period": "7"})
        active = CalibrationResult(
            line=Calibration(0.9, 0), updated_at=datetime(2026, 6, 4, 6, 30, tzinfo=UTC),
            valid_days=6, period="7", effective_days=7, since=None, reference_w=6000, error_w=126,
        )
        entry.runtime_data = SimpleNamespace(solar=SimpleNamespace(
            status="ready", reason=None, active_result=active,
        ))
        self.hass.config.components.add("frontend")
        self.frontend_request("fictional-viewer", "en-US,en;q=0.9")
        profile = await async_user_store(self.hass, "fictional-viewer")
        await profile.async_set_item("language", {"language": "zh-Hans"})
        manager = self.hass.config_entries.options
        menu = await manager.async_init(entry.entry_id)
        flow_id = menu["flow_id"]
        page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        self.assertIn("自动校准 · 已校准", page["description_placeholders"]["status"])
        period = FlowManagerResourceView(None)._prepare_result_json(page)["data_schema"][1]
        self.assertEqual([option["label"] for option in period["selector"]["select"]["options"]],
                         ["3 天", "7 天", "10 天（系统最高）"])
        with patch.object(history, "async_read_samples", return_value=trace(0.75, 0)):
            preview = await manager.async_configure(
                flow_id, {"mode": "manual", "flow_action": "run_calibration"},
            )
        text = preview["description_placeholders"]["comparison"]
        self.assertIn("本次基准功率 · 3,000 W", text)
        self.assertIn("基准功率明显降低，请检查是否存在遮挡或限流。", text)
        await manager.async_configure(flow_id, {"flow_action": "cancel"})
        await manager.async_configure(flow_id, {"extra_action": "cancel"})

    async def test_viewer_language_priority_and_fallbacks(self):
        entry = self.calibration_entry()
        self.hass.config.components.add("frontend")
        self.hass.config.language = "it"
        manager = self.hass.config_entries.options
        profile = await async_user_store(self.hass, "fictional-viewer")
        await profile.async_set_item("language", {"language": "zh-Hans"})
        for user_id, context, browser, expected in (
            ("fictional-viewer", {"language": "fr"}, "de-DE", "3 jours"),
            ("another-viewer", {}, "de-DE,de;q=0.9", "3 Tage"),
            ("another-viewer", {}, "zh-CN", "3 天"),
            ("another-viewer", {}, "", "3 giorni"),
        ):
            with self.subTest(user_id=user_id, browser=browser):
                self.frontend_request(user_id, browser)
                menu = await manager.async_init(entry.entry_id, context=context)
                flow_id = menu["flow_id"]
                page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
                options = page["data_schema"].schema["period"].config["options"]
                self.assertEqual(options[0]["label"], expected)
                await manager.async_configure(flow_id, {"flow_action": "cancel"})
                await manager.async_configure(flow_id, {"extra_action": "cancel"})

    async def test_one_run_one_read_until_finish(self):
        entry = self.calibration_entry(solar_calibration={
            "mode": "off", "since": "2026-06-03T06:30:00+00:00",
        })
        committed_before_finish = deepcopy(dict(entry.options))
        manager = self.hass.config_entries.options
        menu = await manager.async_init(entry.entry_id, context={"language": "zh-Hans"})
        flow_id = menu["flow_id"]
        view = FlowManagerResourceView(None)
        read = self.enterContext(patch.object(history, "async_read_samples", return_value=trace(0.9, 0)))
        page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        fields = view._prepare_result_json(page)["data_schema"]
        actions = fields[-1]["selector"]["select"]["options"]
        self.assertEqual(actions, ["save", "run_calibration", "back", "cancel"])
        self.assertEqual(fields[-1]["default"], "save")
        now = datetime(2026, 6, 4, 12, tzinfo=ZoneInfo("Asia/Shanghai"))
        calculated = datetime(2026, 6, 4, 4, 0, 5, tzinfo=UTC)
        with patch.object(dt_util, "now", return_value=now), patch.object(
            dt_util, "utcnow", return_value=calculated,
        ):
            preview = await manager.async_configure(flow_id, {
                "mode": "manual", "period": "7", "since": "2026-06-03 14:30:00",
                "clear_since": True, "flow_action": "run_calibration",
            })
        self.assertEqual(preview["step_id"], "solar_calibration_result")
        native = view._prepare_result_json(preview)
        self.assertEqual([item["name"] for item in native["data_schema"]], ["flow_action"])
        action = native["data_schema"][0]
        result_actions = action["selector"]["select"]["options"]
        self.assertEqual(result_actions, ["use_result", "back", "cancel"])
        self.assertEqual(action["default"], "use_result")
        first_preview_text = native["description_placeholders"]["comparison"]
        self.assertIn("7 天中有 3 个有效日", first_preview_text)
        self.assertIn("理论功率为 4,000 W 时", first_preview_text)
        self.assertIn("本次基准功率 · 3,600 W", first_preview_text)
        self.assertIn("本次校准 · 0 W", first_preview_text)
        self.assertNotIn("变化", first_preview_text)
        self.assertNotIn("明显降低", first_preview_text)
        self.assertNotIn("当前", first_preview_text)
        self.assertEqual(entry.options, committed_before_finish)
        menu = await manager.async_configure(flow_id, {"flow_action": "use_result"})
        self.assertEqual(menu["step_id"], "ecomain_local_options")
        self.assertEqual(menu["data_schema"]({})["extra_action"], "finish")
        self.assertEqual(entry.options, committed_before_finish)
        finished = (await manager.async_configure(flow_id, {"extra_action": "finish"}))["data"]
        self.assertNotIn("since", finished["solar_calibration"])
        self.assertEqual(finished["solar_calibration"], {
            "mode": "manual", "period": "7", "manual_result": {
                "slope": 0.9, "offset_w": 0, "updated_at": calculated.isoformat(),
                "period": "7", "effective_days": 7, "valid_days": 3, "since": None,
                "reference_w": 4000, "error_w": 0,
            },
        })
        self.assertEqual(entry.options, finished)
        read.assert_awaited_once()
        self.assertEqual(read.await_args.args[2:], (
            datetime(2026, 5, 28, 4, tzinfo=UTC), datetime(2026, 6, 3, 16, tzinfo=UTC),
        ))
        self.mocks["read_holding_registers"].assert_not_called()

    async def test_warning_uses_this_window_even_when_error_improves(self):
        entry = self.calibration_entry(solar_calibration={"mode": "auto", "period": "7"})
        result = CalibrationResult(
            line=Calibration(0.9, 0), updated_at=datetime(2026, 6, 4, 6, 30, tzinfo=UTC),
            valid_days=6, period="7", effective_days=7, since=None, reference_w=6000, error_w=126,
        )
        active = SimpleNamespace(status="frozen", reason="downward_shift", active_result=result)
        entry.runtime_data = SimpleNamespace(solar=active)
        manager = self.hass.config_entries.options
        menu = await manager.async_init(entry.entry_id, context={"language": "zh-Hans"})
        flow_id = menu["flow_id"]
        page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        self.assertIn("126 W", page["description_placeholders"]["status"])

        async def read(hass, entry, start, end):
            # An automatic refresh during the read must not change the comparison.
            active.active_result = replace(result, line=Calibration(0.75, 0))
            return trace(0.75, 0)

        with patch.object(history, "async_read_samples", side_effect=read), patch.object(
            editor, "result_from_fit", wraps=editor.result_from_fit,
        ) as capture:
            preview = await manager.async_configure(
                flow_id, {"mode": "manual", "flow_action": "run_calibration"},
            )
        fit = capture.call_args.args[0]
        self.assertEqual((fit.comparison_error_w, fit.error_w), (337.5, 0))
        text = preview["description_placeholders"]["comparison"]
        self.assertIn("4,000 W", text)
        self.assertNotIn("6,000 W", text)
        self.assertNotIn("126 W", text)
        self.assertEqual(text.count("基准功率明显降低，请检查是否存在遮挡或限流。"), 1)
        self.assertIn("典型误差（按本次有效历史计算）", text)
        self.assertIn("当前校准 · 338 W", text)
        self.assertIn("本次校准 · 0 W", text)
        self.assertIn("当前基准功率 · 3,600 W  \n本次基准功率 · 3,000 W  \n变化 · −600 W", text)
        await manager.async_configure(flow_id, {"flow_action": "use_result"})
        await manager.async_configure(flow_id, {"extra_action": "finish"})
        adopted = entry.options["solar_calibration"]["manual_result"]
        self.assertEqual((adopted["slope"], adopted["reference_w"], adopted["error_w"]), (0.75, 4000, 0))

    async def test_back_shows_the_current_auto_result_that_save_will_keep(self):
        entry = self.calibration_entry(solar_calibration={"mode": "auto", "period": "7"})
        committed_before_finish = deepcopy(dict(entry.options))
        active = SimpleNamespace(
            status="learning", reason="insufficient_history", active_result=None,
            valid_days=2, effective_days=7,
        )
        entry.runtime_data = SimpleNamespace(solar=active)
        manager = self.hass.config_entries.options
        menu = await manager.async_init(entry.entry_id, context={"language": "en"})
        flow_id = menu["flow_id"]
        await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        error = await manager.async_configure(flow_id, {"flow_action": "run_calibration"})
        self.assertEqual(error["errors"], {"base": "solar_manual_required"})
        read = self.enterContext(patch.object(history, "async_read_samples", return_value=trace()))
        preview = await manager.async_configure(flow_id, {
            "mode": "manual", "period": "3", "flow_action": "run_calibration",
        })
        self.assertEqual(preview["step_id"], "solar_calibration_result")

        active.status, active.reason = "ready", None
        active.active_result = CalibrationResult(
            line=Calibration(0.9, 0), updated_at=datetime(2026, 6, 4, 6, 30, tzinfo=UTC),
            valid_days=6, period="7", effective_days=7, since=None, reference_w=6000, error_w=126,
        )
        self.retention.return_value = history.Retention(30, True)
        page = await manager.async_configure(flow_id, {"flow_action": "back"})
        self.assertFalse(page["errors"])
        self.assertIn("5,400 W", page["description_placeholders"]["status"])
        fields = FlowManagerResourceView(None)._prepare_result_json(page)["data_schema"]
        self.assertEqual([fields[i]["default"] for i in (0, 1, -1)], ["manual", "3", "save"])
        self.assertIn("30 days", fields[1]["selector"]["select"]["options"][-1]["label"])
        menu = await manager.async_configure(flow_id, {"flow_action": "save"})
        self.assertEqual(menu["step_id"], "ecomain_local_options")
        self.assertEqual(menu["data_schema"]({})["extra_action"], "finish")
        self.assertEqual(entry.options, committed_before_finish)
        await manager.async_configure(flow_id, {"extra_action": "finish"})
        self.assertEqual(entry.options["solar_calibration"]["mode"], "manual")
        self.assertEqual(
            entry.options["solar_calibration"]["manual_result"], active.active_result.as_dict()
        )
        read.assert_awaited_once()

    async def test_native_back_and_cancel_preserve_previous_manual_result(self):
        previous = CalibrationResult(
            line=Calibration(0.9, 0), updated_at=datetime(2026, 6, 4, 6, 30, tzinfo=UTC),
            valid_days=6, period="7", effective_days=7, since=None, reference_w=6000, error_w=126,
        )
        saved = {"mode": "direct", "period": "14", "manual_result": previous.as_dict()}
        entry = self.calibration_entry(solar_calibration=deepcopy(saved))
        manager = self.hass.config_entries.options
        menu = await manager.async_init(entry.entry_id, context={"language": "en"})
        flow_id = menu["flow_id"]
        view = FlowManagerResourceView(None)
        read = self.enterContext(patch.object(history, "async_read_samples", return_value=trace(0.9, 0)))
        await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        request = {"mode": "manual", "since": "2026-05-31 12:30:00", "flow_action": "run_calibration"}
        now = datetime(2026, 6, 4, 12, tzinfo=ZoneInfo("Asia/Shanghai"))
        self.enterContext(patch.object(dt_util, "now", return_value=now))
        preview = await manager.async_configure(flow_id, request)
        self.assertEqual(read.await_args.args[2], datetime(2026, 5, 31, 4, 30, tzinfo=UTC))
        native = view._prepare_result_json(preview)
        text = native["description_placeholders"]["comparison"]
        self.assertIn("Previous Manual Baseline Power", text)
        self.assertIn("Previous Manual Calibration", text)
        self.assertIn("Change · 0 W", text)
        self.assertIn("10 days", text)
        self.assertEqual(native["data_schema"][0]["default"], "use_result")
        page = await manager.async_configure(flow_id, {"flow_action": "back"})
        fields = view._prepare_result_json(page)["data_schema"]
        self.assertEqual(fields[0]["default"], "manual")
        self.assertNotIn("default", fields[1])
        self.assertNotIn("default", fields[2])
        self.assertEqual(fields[2]["description"]["suggested_value"], request["since"])
        self.assertEqual(fields[-1]["default"], "save")
        read.assert_awaited_once()
        second = await manager.async_configure(flow_id, {"flow_action": "run_calibration"})
        self.assertEqual(second["step_id"], "solar_calibration_result")
        self.assertEqual(read.await_args.args[2], datetime(2026, 5, 25, 4, tzinfo=UTC))
        await manager.async_configure(flow_id, {"flow_action": "cancel"})
        await manager.async_configure(flow_id, {"extra_action": "finish"})
        self.assertEqual(entry.options["solar_calibration"], saved)
        self.assertEqual(read.await_count, 2)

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

        hint = "无法读取功率历史，自动校准暂不可用。"
        missing = await read_status(None)
        self.assertEqual(missing.count(hint), 1)
        self.assertEqual(missing.count("无法读取"), 1)
        failed = await read_status(history.Retention(10, True))
        self.assertEqual(failed.count("暂时无法读取功率历史。"), 1)
        self.assertEqual(failed.count("无法读取"), 1)
        self.retention.return_value = None
        await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})
        error = await manager.async_configure(flow_id, {
            "mode": "manual", "flow_action": "run_calibration",
        })
        self.assertEqual(error["errors"], {"base": "solar_run_recorder_required"})
        with_banner = error["description_placeholders"]["status"]
        self.assertNotIn("无法读取", with_banner)
        await manager.async_configure(flow_id, {"flow_action": "cancel"})
        details = (
            "2026-12-18 14:30:00", "发电基准示例", "典型误差", "126 W",
            "理论功率 1,500 W 时，基准功率 1,350 W",
            "理论功率 3,000 W 时，基准功率 2,700 W",
            "理论功率 6,000 W 时，基准功率 5,400 W",
        )
        for status in (missing, failed, with_banner):
            self.assertNotIn("Recorder", status)
            self.assertIn("暂时沿用上次校准结果。", status)
            self.assertIn("10 天中有 8 个有效日", status)
            self.assertNotIn("固定偏差", status)
            self.assertNotIn("比例系数", status)
            for detail in details:
                self.assertIn(detail, status)

        active.status = "unavailable"
        active.active_result = None
        missing = await read_status(None)
        self.assertEqual(missing.count(hint), 1)
        self.assertEqual(missing.count("暂不可用"), 1)
        active.status, active.reason = "learning", "downward_shift"
        for policy in (history.Retention(10, True), None):
            with self.subTest(policy=policy):
                status = await read_status(policy)
                self.assertIn("恢复", status)
                self.assertEqual(hint in status, policy is None)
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
        self.assertEqual(fields[4]["selector"]["select"]["options"],
                         ["save", "run_calibration", "back", "cancel"])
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
