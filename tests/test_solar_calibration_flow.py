"""Exercise the calibration draft through the displayed options forms."""

from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime
from importlib import import_module
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import voluptuous as vol

from flow_test_support import load_flow, submit_values
from test_translation_completeness import ROOT, flatten

SINCE = "2026-12-18T06:30:00+00:00"
LOCAL = "2026-12-18 14:30:00"


class SolarCalibrationFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ConfigFlow = load_flow(self)
        self.history = import_module("custom_components.enecess.ecomain.solar.history")
        self.calibration = import_module("custom_components.enecess.ecomain.solar.calibration")
        model = import_module("custom_components.enecess.ecomain.solar.model")
        self.result = model.CalibrationResult(
            line=model.Calibration(0.9, 0),
            updated_at=datetime(2026, 12, 18, 6, 30, tzinfo=UTC),
            valid_days=6, period="7", effective_days=7, since=None,
            reference_w=6000, error_w=126,
        )
        self.Retention = self.history.Retention
        self.retention = self.enterContext(
            patch.object(self.history, "recorder_retention", return_value=self.Retention(10, True))
        )
        self.enterContext(patch("custom_components.enecess.flows.options.async_remove_deselected_entries"))

        async def translated(hass, language, category, integrations):
            path = ROOT / "translations" / f"{language}.json"
            return flatten(json.loads(path.read_text(encoding="utf-8"))[category],
                           f"component.enecess.{category}")

        translations = import_module("homeassistant.helpers.translation")
        translations.async_get_translations.side_effect = translated

    def options(self, *, firmware=140, mode="manual", device="ecomain", **options):
        entry = SimpleNamespace(
            entry_id="fictional-calibration",
            data={
                "device_type": device,
                "mode": mode,
                "ecomain_serial": "FICTIONAL-CALIBRATION",
                "ecomain_host": "192.0.2.22",
                "ecomain_firmware_version": firmware,
                "ecomain_selected_slaves": [4],
            },
            options=options,
        )
        flow = self.ConfigFlow.async_get_options_flow(entry)
        flow.context = {}
        flow.hass = SimpleNamespace(config=SimpleNamespace(language="zh-Hans"))
        flow._update_entry_data = Mock()
        return flow

    async def submit(self, flow, form, **values):
        step = getattr(flow, "async_step_" + form["step_id"])
        return await step(submit_values(form, values))

    async def editor(self, flow, menu=None):
        if menu is None:
            menu = await flow._show_options_menu()
        actions = menu["data_schema"].schema["extra_action"].config["options"]
        self.assertIn("solar_calibration", actions)
        self.assertEqual(actions[actions.index("solar_configuration") + 1], "solar_calibration")
        return await self.submit(flow, menu, extra_action="solar_calibration")

    async def test_only_local_solar_and_both_sources(self):
        for params in (
            {"mode": "cloud"}, {"device": "ecoplug"}, {"firmware": 139},
            {"firmware": None}, {"ecomain_selected_slaves": []},
        ):
            with self.subTest(params=params):
                flow = self.options(**params)
                rejected = await flow.async_step_solar_calibration()
                self.assertEqual(rejected["type"], "abort")
        for mode in ("direct", "auto", "manual"):
            for source in ("solar_estimated_power", "solar_actual_power"):
                with self.subTest(mode=mode, source=source):
                    flow = self.options(solar_measurement_types=[source])
                    page = await self.editor(flow)
                    modes = page["data_schema"].schema["mode"].config["options"]
                    self.assertEqual(modes, ["off", "direct", "auto", "manual"])
                    self.assertEqual(submit_values(page, {})["mode"], "off")
                    error = await self.submit(flow, page, mode=mode)
                    self.assertEqual(error["errors"], {"base": "solar_sources_required"})
                    self.assertNotIn("solar_calibration", flow._options)

                    flow = self.options()
                    menu = await self.submit(flow, await self.editor(flow), mode=mode)
                    blocked = await self.submit(flow, menu, ecomain_selected_slaves=[])
                    self.assertEqual(blocked["errors"], {"base": "solar_in_use"})
                    measurements = await self.submit(flow, blocked, extra_action="measurement_types")
                    blocked = await self.submit(flow, measurements, solar_measurement_types=[source])
                    self.assertEqual(blocked["errors"], {"base": "solar_in_use"})
                    menu = await self.submit(flow, blocked, flow_action="cancel")
                    menu = await self.submit(flow, await self.editor(flow, menu), mode="off")
                    finished = await self.submit(flow, menu, ecomain_selected_slaves=[])
                    self.assertEqual(finished["data"]["ecomain_selected_slaves"], [])

    async def test_capability_loss_preserves_draft_and_dependencies(self):
        saved = {"mode": "auto", "period": "7", "since": SINCE}
        for firmware in (None, 139):
            with self.subTest(firmware=firmware):
                flow = self.options(firmware=firmware, solar_calibration=saved)
                menu = await flow._show_options_menu()
                actions = menu["data_schema"].schema["extra_action"].config["options"]
                self.assertNotIn("solar_calibration", actions)
                blocked = await self.submit(flow, menu, ecomain_selected_slaves=[])
                self.assertEqual(blocked.get("errors"), {"base": "solar_in_use"})
                form = await self.submit(flow, blocked, extra_action="measurement_types")
                menu = await self.submit(flow, form, measurement_types=["power"])
                result = await self.submit(flow, menu)
                self.assertEqual(result["data"]["solar_calibration"], saved)

    async def test_retention_presets_and_fixed_recovery(self):
        for days, fixed in (
            (1, []), (2, []), (3, []), (5, [3]), (7, [3]), (10, [3, 7]),
            (14, [3, 7]), (30, [3, 7, 14]),
        ):
            with self.subTest(days=days):
                self.retention.return_value = self.Retention(days, True)
                flow = self.options()
                page = await self.editor(flow)
                fields = page["data_schema"].schema
                marker = next(key for key in fields if str(key) == "period")
                choices = fields[marker].config["options"]
                self.assertEqual([item["value"] for item in choices],
                                 [*(str(n) for n in fixed), "system"])
                self.assertEqual([item["label"] for item in choices],
                                 [*(f"{n} 天" for n in fixed), f"{days} 天（系统最高）"])
                self.assertEqual(page["description_placeholders"]["history"], "")
                self.assertIsInstance(marker, vol.Required)
                default = "14" if days > 14 else "system"
                self.assertEqual(submit_values(page, {})["period"], default)
                menu = await self.submit(flow, page, mode="auto")
                result = await self.submit(flow, menu)
                self.assertEqual(result["data"]["solar_calibration"], {"mode": "auto", "period": default})

        for cap in (7, 14):
            with self.subTest(cap=cap):
                flow = self.options(solar_calibration={"mode": "auto", "period": "14"})
                for days in (30, cap, 30):
                    self.retention.return_value = self.Retention(days, True)
                    page = await self.editor(flow)
                    marker = next(key for key in page["data_schema"].schema if str(key) == "period")
                    hint = page["description_placeholders"]["history"]
                    if days == 30:
                        self.assertEqual(submit_values(page, {})["period"], "14")
                        self.assertEqual(hint, "")
                    else:
                        self.assertIsInstance(marker, vol.Optional)
                        self.assertIs(marker.default, vol.UNDEFINED)
                        self.assertNotIn("period", submit_values(page, {}))
                        self.assertIn("14 天", hint)
                        self.assertEqual("最多" in hint, cap == 7)
                        if cap == 7:
                            self.assertIn("7 天", hint)
                    menu = await self.submit(flow, page)
                    result = await self.submit(flow, menu)
                    self.assertEqual(result["data"]["solar_calibration"]["period"], "14")
                    flow = self.options(**result["data"])

                self.retention.return_value = self.Retention(cap, True)
                menu = await self.submit(flow, await self.editor(flow), period="system")
                result = await self.submit(flow, menu)
                self.assertEqual(result["data"]["solar_calibration"]["period"], "system")

        self.retention.return_value = self.Retention(10, False)
        page = await self.editor(self.options())
        self.assertEqual(page["data_schema"].schema["period"].config["options"][-1]["label"],
                         "10 天（系统保留设置，自动清理已关闭）")

    async def test_no_recorder_keeps_existing_auto_and_allows_direct(self):
        self.retention.return_value = None
        flow = self.options()
        page = await self.editor(flow)
        self.assertNotIn("period", page["data_schema"].schema)
        self.assertEqual(page["description_placeholders"]["status"], "已关闭")
        self.assertNotIn("Recorder", "".join(page["description_placeholders"].values()))
        error = await self.submit(flow, page, mode="auto")
        self.assertEqual(error["errors"], {"base": "solar_recorder_required"})
        self.assertNotIn("Recorder", "".join(error["description_placeholders"].values()))
        menu = await self.submit(flow, error, mode="direct", since=LOCAL)
        result = await self.submit(flow, menu)
        self.assertEqual(result["data"]["solar_calibration"], {"mode": "direct"})
        page = await self.editor(self.options(**result["data"]))
        self.assertEqual(page["description_placeholders"], {"status": "直接计算", "history": ""})

        saved = {"mode": "auto", "period": "7", "since": SINCE}
        hint = "无法读取功率历史，自动校准暂不可用。"
        for has_runtime in (False, True):
            with self.subTest(has_runtime=has_runtime):
                flow = self.options(solar_calibration=saved.copy())
                if has_runtime:
                    flow._entry.runtime_data = SimpleNamespace(solar=SimpleNamespace(
                        status="unavailable", reason="history_unavailable", active_result=None,
                        effective_days=7, valid_days=0,
                    ))
                page = await self.editor(flow)
                self.assertEqual(submit_values(page, {})["mode"], "auto")
                status = page["description_placeholders"]["status"]
                self.assertEqual(status.count(hint), 1)
                self.assertEqual(status.count("暂不可用"), 1)
                self.assertNotIn("暂时无法读取", status)
                if has_runtime:
                    self.assertIn("7 天中有 0 个有效日", status)
                menu = await self.submit(flow, page, since=LOCAL)
                self.assertEqual((await self.submit(flow, menu))["data"]["solar_calibration"], saved)

        flow = self.options(solar_calibration=saved.copy())
        flow._entry.runtime_data = SimpleNamespace(solar=SimpleNamespace(
            status="frozen", reason="history_unavailable", active_result=self.result,
        ))
        menu = await self.submit(flow, await self.editor(flow), mode="off")
        page = await self.editor(flow, menu)
        self.assertEqual(page["description_placeholders"]["status"].count(hint), 1)
        error = await self.submit(flow, page, mode="auto")
        self.assertEqual(error["errors"], {"base": "solar_recorder_required"})
        status = error["description_placeholders"]["status"]
        self.assertIn("暂时沿用上次校准结果。", status)
        self.assertIn("理论功率 6,000 W 时，基准功率 5,400 W", status)
        self.assertNotIn("Recorder", "".join(error["description_placeholders"].values()))
        self.assertNotIn("无法读取", status)

    async def test_missing_history_banner_replaces_generic_unavailability(self):
        self.retention.return_value = None
        for has_runtime in (False, True):
            with self.subTest(has_runtime=has_runtime):
                flow = self.options(solar_calibration={"mode": "auto", "period": "7"})
                if has_runtime:
                    flow._entry.runtime_data = SimpleNamespace(solar=SimpleNamespace(
                        status="unavailable", reason="history_unavailable", active_result=None,
                        effective_days=7, valid_days=0,
                    ))
                menu = await self.submit(flow, await self.editor(flow), mode="off")
                error = await self.submit(flow, await self.editor(flow, menu), mode="auto")
                self.assertEqual(error["errors"], {"base": "solar_recorder_required"})
                status = error["description_placeholders"]["status"]
                self.assertIn("自动校准", status)
                self.assertNotIn("暂不可用", status)
                self.assertNotIn("无法读取", status)
                if has_runtime:
                    self.assertIn("7 天中有 0 个有效日", status)

    async def test_history_banner_replaces_only_the_matching_frozen_reason(self):
        rejected = self.calibration.Fit(None, 2, 8, 6000)
        for reason, message, after_read_error, after_rejection in (
            ("history_unavailable", "暂时无法读取功率历史。", 0, 1),
            ("insufficient_history", "历史数据还不够。", 1, 0),
            ("downward_shift", "正在等待正常发电恢复。", 1, 1),
        ):
            flow = self.options(solar_calibration={"mode": "auto", "period": "7"})
            flow._entry.runtime_data = SimpleNamespace(solar=SimpleNamespace(
                status="frozen", reason=reason, active_result=self.result,
            ))
            page = await self.editor(flow)
            status = page["description_placeholders"]["status"]
            self.assertEqual(status.count(message), 1)
            self.assertNotIn("自动校准暂不可用", status)
            for fit, banner, count in (
                (None, "solar_history_unavailable", after_read_error),
                (rejected, "solar_insufficient_history", after_rejection),
            ):
                with self.subTest(reason=reason, banner=banner), patch.object(
                    self.history, "async_fit_history", return_value=fit,
                ):
                    failed = await self.submit(flow, page, mode="manual", flow_action="run_calibration")
                    self.assertEqual(failed["errors"], {"base": banner})
                    status = failed["description_placeholders"]["status"]
                    self.assertEqual(status.count(message), count)
                    self.assertIn("暂时沿用上次校准结果。", status)
                    self.assertIn(LOCAL, status)
                    self.assertIn("5,400 W", status)
                    self.assertIn("126 W", status)

    async def test_status_uses_effective_runtime_not_unsaved_mode(self):
        flow = self.options(solar_calibration={"mode": "auto", "period": "7"})
        active = SimpleNamespace(
            status="ready", reason=None, valid_days=6, effective_days=7,
            active_result=self.result,
        )
        flow._entry.runtime_data = SimpleNamespace(solar=active)
        menu = await self.submit(flow, await self.editor(flow), mode="off")
        page = await self.editor(flow, menu)
        self.assertEqual(submit_values(page, {})["mode"], "off")
        status = page["description_placeholders"]["status"]
        with self.subTest(state="ready"):
            self.assertIn("自动校准 · 已校准", status)
            self.assertIn("7 天中有 6 个有效日", status)
            self.assertIn(LOCAL, status)
            self.assertIn("发电基准示例", status)
            self.assertIn("理论功率 1,500 W 时，基准功率 1,350 W", status)
            self.assertIn("理论功率 3,000 W 时，基准功率 2,700 W", status)
            self.assertIn("理论功率 6,000 W 时，基准功率 5,400 W", status)
            self.assertIn("典型误差", status)
            self.assertIn("126 W", status)
            self.assertNotIn("固定偏差", status)
            self.assertNotIn("比例系数", status)
        for state, reason, expected in (
            ("frozen", "downward_shift", "恢复"),
            ("learning", "expired", "过期"),
            ("learning", "insufficient_history", "自动校准 · 正在积累历史数据。"),
            ("unavailable", "history_unavailable", "暂时无法读取功率历史。"),
        ):
            with self.subTest(reason=reason):
                active.status, active.reason = state, reason
                if state != "frozen":
                    active.active_result = None
                menu = await self.submit(flow, page, flow_action="cancel")
                page = await self.editor(flow, menu)
                status = page["description_placeholders"]["status"]
                self.assertEqual(status.count(expected), 1)
                self.assertEqual("暂时沿用上次校准结果。" in status, state == "frozen")
                if state == "learning":
                    self.assertIn("7 天中有 6 个有效日", status)
                for detail in (LOCAL, "发电基准示例", "典型误差", "5,400 W"):
                    self.assertEqual(detail in status, state == "frozen")

    async def test_manual_without_recorder_has_no_auto_hint_or_invented_result(self):
        self.retention.return_value = None
        flow = self.options()
        page = await self.editor(flow)
        self.assertIn("manual", page["data_schema"].schema["mode"].config["options"])
        menu = await self.submit(flow, page, mode="manual", since=LOCAL)
        finished = await self.submit(flow, menu)
        self.assertEqual(finished["data"]["solar_calibration"], {"mode": "manual", "since": SINCE})

        for result in (None, self.result):
            with self.subTest(result=result):
                saved = dict(finished["data"]["solar_calibration"])
                if result:
                    saved["manual_result"] = result.as_dict()
                flow = self.options(solar_calibration=saved)
                flow._entry.runtime_data = SimpleNamespace(solar=SimpleNamespace(
                    status="ready" if result else "pending", reason=None,
                    active_result=result, effective_days=7 if result else None,
                    valid_days=6 if result else 0,
                ))
                page = await self.editor(flow)
                status = page["description_placeholders"]["status"]
                self.assertNotIn("Recorder", status)
                if result:
                    self.assertIn("手动校准 · 已校准", status)
                    self.assertIn("5,400 W", status)
                    self.assertIn("126 W", status)
                else:
                    self.assertIn("待手动校准", status)
                    self.assertNotIn("发电基准示例", status)
                    self.assertNotIn("典型误差", status)
                menu = await self.submit(flow, page, clear_since=True, since=LOCAL)
                finished_again = await self.submit(flow, menu)
                self.assertEqual(finished_again["data"]["solar_calibration"],
                                 {k: v for k, v in saved.items() if k != "since"})

    async def test_warning_stays_with_active_manual_result_until_finish(self):
        saved = {"mode": "manual", "period": "7", "manual_result": self.result.as_dict(),
                 "needs_recalibration": True}
        flow = self.options(solar_calibration=deepcopy(saved))
        flow._entry.runtime_data = SimpleNamespace(solar=SimpleNamespace(
            status="ready", reason=None, active_result=self.result,
        ))
        new_fit = self.calibration.Fit(self.calibration.Calibration(1, 0), 6, 8, 6000, 0, 126)
        self.enterContext(patch.object(
            self.history, "async_fit_history", side_effect=[None, new_fit, new_fit],
        ))
        warning = "安装参数已变更，建议重新校准。"
        page = await self.editor(flow)
        failed = await self.submit(flow, page, since=LOCAL, flow_action="run_calibration")
        self.assertEqual(failed["errors"], {"base": "solar_history_unavailable"})
        self.assertIn(warning, failed["description_placeholders"]["status"])
        preview = await self.submit(flow, failed, flow_action="run_calibration")
        page = await self.submit(flow, preview, flow_action="back")
        self.assertIn(warning, page["description_placeholders"]["status"])
        preview = await self.submit(flow, page, flow_action="run_calibration")
        menu = await self.submit(flow, preview, flow_action="use_result")
        page = await self.editor(flow, menu)
        self.assertIn(warning, page["description_placeholders"]["status"])
        self.assertEqual(flow._options["solar_calibration"]["manual_result"]["slope"], 1)
        self.assertNotIn("needs_recalibration", flow._options["solar_calibration"])
        menu = await self.submit(flow, page, mode="direct")
        finished = await self.submit(flow, menu)
        self.assertEqual(finished["data"]["solar_calibration"], {**saved, "mode": "direct"})

    async def test_leaving_manual_restores_only_the_committed_result(self):
        previous = {**self.result.as_dict(), "slope": 0.8123456789, "offset_w": -123.456789}
        saved = {"mode": "auto", "period": "7", "manual_result": previous,
                 "needs_recalibration": True}
        for mode in ("off", "direct", "auto"):
            with self.subTest(mode=mode):
                flow = self.options(solar_calibration=deepcopy(saved))
                flow._entry.runtime_data = SimpleNamespace(solar=SimpleNamespace(
                    status="ready", reason=None, active_result=self.result,
                ))
                page = await self.editor(flow)
                self.assertIn("manual", page["data_schema"].schema["mode"].config["options"])
                self.assertNotIn("安装参数已变更", page["description_placeholders"]["status"])
                menu = await self.submit(flow, page, mode="manual", period="3")
                self.assertEqual(flow._options["solar_calibration"], {
                    "mode": "manual", "period": "3", "manual_result": self.result.as_dict(),
                })
                self.assertEqual(flow._entry.options["solar_calibration"], saved)
                page = await self.editor(flow, menu)
                menu = await self.submit(flow, page, mode=mode)
                finished = await self.submit(flow, menu)
                self.assertEqual(finished["data"]["solar_calibration"],
                                 {**saved, "mode": mode, "period": "3"})

    def test_manual_comparison_identifies_the_selected_current_and_previous_results(self):
        editor = import_module("custom_components.enecess.flows.ecomain.calibration")
        saved = {"mode": "direct", "manual_result": self.result.as_dict()}
        entry = self.options(solar_calibration=saved)._entry
        draft = editor.CalibrationOptions(mode="manual")
        self.assertEqual(editor._comparison(entry, draft), (self.result, "previous"))
        entry.runtime_data = SimpleNamespace(solar=SimpleNamespace(active_result=self.result))
        saved["mode"] = "manual"
        draft = replace(draft, manual_result=self.result)
        self.assertEqual(editor._comparison(entry, draft), (self.result, "current"))
        selected = replace(self.result, reference_w=8000)
        self.assertEqual(editor._comparison(entry, replace(draft, manual_result=selected)),
                         (selected, "selected"))
        saved["mode"] = "auto"
        self.assertEqual(editor._comparison(entry, draft), (self.result, "selected"))
        self.assertEqual(editor._comparison(entry, replace(draft, mode="auto")),
                         (self.result, "current"))

    async def test_manual_preserves_unavailable_period_and_exact_start(self):
        self.retention.return_value = self.Retention(7, True)
        saved = {"mode": "direct", "period": "14", "since": "2026-12-18T06:30:00.123456+00:00",
                 "manual_result": self.result.as_dict(), "needs_recalibration": True}
        flow = self.options(solar_calibration=deepcopy(saved))
        page = await self.editor(flow)
        self.assertNotIn("period", submit_values(page, {}))
        self.assertIn("14 天", page["description_placeholders"]["history"])
        self.assertIn("manual", page["data_schema"].schema["mode"].config["options"])
        menu = await self.submit(flow, page, mode="manual", since=LOCAL)
        saved["mode"] = "manual"
        self.assertEqual(flow._options["solar_calibration"], saved)
        page = await self.editor(flow, menu)
        menu = await self.submit(flow, page, since=datetime.fromisoformat(LOCAL))
        self.assertEqual(flow._options["solar_calibration"], saved)
        page = await self.editor(flow, menu)
        menu = await self.submit(flow, page, since=LOCAL, clear_since=True, period="system")
        finished = await self.submit(flow, menu)
        del saved["since"]
        self.assertEqual(finished["data"]["solar_calibration"], {**saved, "period": "system"})

    async def test_back_retry_and_cancel_keep_selected_result(self):
        flow = self.options(solar_calibration={"mode": "auto", "period": "7"})
        flow._entry.runtime_data = SimpleNamespace(solar=SimpleNamespace(
            status="ready", reason=None, active_result=replace(
                self.result, line=self.calibration.Calibration(1.1, 0),
            ),
        ))
        fit = self.enterContext(patch.object(self.history, "async_fit_history", side_effect=[
            self.calibration.Fit(self.result.line, 6, 8, 6000, 126, 480),
            self.calibration.Fit(self.calibration.Calibration(0.94, -180), 3, 8, 6000, 48, 122),
            None,
        ]))
        page = await self.editor(flow)
        first = await self.submit(flow, page, mode="manual", flow_action="run_calibration")
        self.assertEqual(first["step_id"], "solar_calibration_result")
        menu = await self.submit(flow, first, flow_action="use_result")
        selected_a = deepcopy(flow._options["solar_calibration"]["manual_result"])
        self.assertEqual(selected_a["slope"], 0.9)
        self.assertEqual(flow._entry.options["solar_calibration"]["mode"], "auto")
        page = await self.editor(flow, menu)
        preview = await self.submit(flow, page, period="3", since=LOCAL, flow_action="run_calibration")
        self.assertEqual(fit.await_args.kwargs["comparison"], self.result.line)
        self.assertEqual(fit.await_args.kwargs["since"], datetime.fromisoformat(SINCE))
        text = preview["description_placeholders"]["comparison"]
        self.assertIn("已选基准功率", text)
        self.assertIn("已选校准", text)
        self.assertNotIn("明显降低", text)
        self.assertEqual([line for line in text.splitlines() if "变化" in line],
                         ["变化 · −120 W", "变化 · −60 W", "变化 · +60 W"])
        self.assertEqual(flow._options["solar_calibration"]["manual_result"], selected_a)

        page = await self.submit(flow, preview, flow_action="back")
        self.assertIsNone(flow._solar_preview)
        self.assertEqual(submit_values(page, {}), {
            "mode": "manual", "period": "3", "clear_since": False, "flow_action": "save",
        })
        start = next(key for key in page["data_schema"].schema if str(key) == "since")
        self.assertEqual(start.description, {"suggested_value": LOCAL})
        failed = await self.submit(flow, page, flow_action="run_calibration")
        self.assertEqual(failed["errors"], {"base": "solar_history_unavailable"})
        self.assertIsNone(fit.await_args.kwargs["since"])
        self.assertEqual(fit.await_args.kwargs["comparison"], self.result.line)
        menu = await self.submit(flow, failed, flow_action="cancel")
        finished = await self.submit(flow, menu, extra_action="finish")
        after_cancel = finished["data"]["solar_calibration"]
        self.assertEqual(after_cancel["manual_result"], selected_a)
        self.assertEqual(after_cancel["period"], "7")
        self.assertEqual(fit.await_count, 3)

    async def test_run_requires_manual_sources_and_history(self):
        rejected = self.calibration.Fit(None, 2, 8, 6000)
        for mode, missing, disabled, result, error in (
            ("off", False, False, None, "solar_manual_required"),
            ("direct", False, False, None, "solar_manual_required"),
            ("auto", False, False, None, "solar_manual_required"),
            ("manual", True, False, None, "solar_sources_required"),
            ("manual", False, True, None, "solar_run_recorder_required"),
            ("manual", False, False, None, "solar_history_unavailable"),
            ("manual", False, False, rejected, "solar_insufficient_history"),
        ):
            with self.subTest(mode=mode, error=error), patch.object(
                self.history, "async_fit_history", return_value=result,
            ) as fit:
                self.retention.return_value = None if disabled else self.Retention(10, True)
                flow = self.options(solar_measurement_types=["solar_actual_power"]) if missing else self.options()
                page = await self.editor(flow)
                failed = await self.submit(
                    flow, page, mode=mode, since=LOCAL, flow_action="run_calibration",
                )
                self.assertEqual(failed["step_id"], "solar_calibration")
                self.assertEqual(failed["errors"], {"base": error})
                self.assertEqual(submit_values(failed, {})["mode"], mode)
                self.assertEqual(submit_values(failed, {})["flow_action"], "save")
                start = next(key for key in failed["data_schema"].schema if str(key) == "since")
                self.assertEqual(start.description, {"suggested_value": LOCAL})
                self.assertNotIn("solar_calibration", flow._options)
                menu = await self.submit(flow, failed, flow_action="back")
                finished = await self.submit(flow, menu, extra_action="finish")
                self.assertNotIn("solar_calibration", finished["data"])
                if error in ("solar_history_unavailable", "solar_insufficient_history"):
                    fit.assert_awaited_once()
                else:
                    fit.assert_not_awaited()

    async def test_examples_use_the_viewers_digit_grouping(self):
        for language, power in (("en", "5,400 W"), ("de", "5.400 W"), ("it", "5.400 W"),
                                ("fr", "5\u202f400 W"), ("pl", "5\xa0400 W")):
            with self.subTest(language=language):
                flow = self.options(solar_calibration={
                    "mode": "manual", "manual_result": self.result.as_dict(),
                })
                flow.context = {"language": language}
                flow._entry.runtime_data = SimpleNamespace(solar=SimpleNamespace(
                    status="ready", reason=None, active_result=self.result,
                ))
                page = await self.editor(flow)
                self.assertIn(power, page["description_placeholders"]["status"])

    async def test_clear_is_single_use_and_cancel_preserves_entry(self):
        flow = self.options(solar_calibration={"mode": "auto", "period": "7", "since": SINCE})
        original = deepcopy(flow._entry.options)
        page = await self.editor(flow)
        fields = list(map(str, page["data_schema"].schema))
        self.assertEqual(fields, ["mode", "period", "since", "clear_since", "flow_action"])
        self.assertEqual(page["data_schema"].schema["flow_action"].config["options"],
                         ["save", "run_calibration", "back", "cancel"])
        for action in ("back", "cancel"):
            menu = await self.submit(flow, page, flow_action=action, since="2026-12-20 01:00:00",
                                     clear_since=True, period="system")
            page = await self.editor(flow, menu)
            defaults = submit_values(page, {})
            self.assertEqual(defaults["period"], "7")
            self.assertFalse(defaults["clear_since"])
            self.assertNotIn("since", defaults)
            marker = next(key for key in page["data_schema"].schema if str(key) == "since")
            self.assertEqual(marker.description["suggested_value"], LOCAL)
        menu = await self.submit(flow, page, since=LOCAL, clear_since=False)
        self.assertEqual(flow._options["solar_calibration"]["since"], SINCE)
        page = await self.editor(flow, menu)
        menu = await self.submit(flow, page, since=LOCAL, clear_since=True, period="system")
        self.assertEqual(flow._options["solar_calibration"], {"mode": "auto", "period": "system"})
        page = await self.editor(flow, menu)
        self.assertFalse(submit_values(page, {})["clear_since"])
        marker = next(key for key in page["data_schema"].schema if str(key) == "since")
        self.assertFalse(marker.description)
        menu = await self.submit(flow, page, flow_action="cancel")
        result = await self.submit(flow, menu, extra_action="cancel")
        self.assertEqual(result["reason"], "user_cancelled")
        self.assertEqual(flow._entry.options, original)
        flow._update_entry_data.assert_not_called()

    async def test_inactive_modes_preserve_limits_unless_explicitly_cleared(self):
        stamp = "2026-12-18T06:30:00.123456+00:00"
        saved = {"mode": "auto", "period": "7", "since": stamp}
        flow = self.options(solar_calibration=saved.copy())
        await self.submit(flow, await self.editor(flow), period="system", since=LOCAL)
        self.assertEqual(flow._options["solar_calibration"], {**saved, "period": "system"})

        for mode in ("off", "direct"):
            with self.subTest(mode=mode):
                flow = self.options(solar_calibration=saved.copy())
                page = await self.editor(flow)
                menu = await self.submit(flow, page, since=LOCAL)
                self.assertEqual(flow._options["solar_calibration"], saved)
                page = await self.editor(flow, menu)
                menu = await self.submit(flow, page, mode=mode, period="system", since="2026-12-16 14:30:00")
                result = await self.submit(flow, menu)
                self.assertEqual(result["data"]["solar_calibration"], {**saved, "mode": mode})
                flow = self.options(**result["data"])
                page = await self.editor(flow)
                menu = await self.submit(flow, page, clear_since=True, since=LOCAL)
                result = await self.submit(flow, menu)
                self.assertEqual(result["data"]["solar_calibration"], {"mode": mode, "period": "7"})

    async def test_set_edit_blank_clear_and_restart(self):
        flow = self.options()
        for values, expected in (
            ({"since": LOCAL}, SINCE),
            ({"since": "2026-12-15 07:00:27"}, "2026-12-14T23:00:27+00:00"),
            ({}, None),
            ({"since": LOCAL}, SINCE),
            ({"since": LOCAL, "clear_since": True}, None),
            ({}, None),
            ({"since": "2026-12-21 14:30:00"}, "2026-12-21T06:30:00+00:00"),
        ):
            with self.subTest(values=values):
                page = await self.editor(flow)
                menu = await self.submit(flow, page, mode="auto", **values)
                finished = await self.submit(flow, menu)
                saved = {"mode": "auto", "period": "system"}
                if expected:
                    saved["since"] = expected
                self.assertEqual(finished["data"]["solar_calibration"], saved)
                flow = self.options(**finished["data"])
