"""Keep translation keys and format placeholders aligned with the source."""

import json
from pathlib import Path
import string
import unittest


ROOT = Path(__file__).resolve().parents[1] / "custom_components/enecess"


def flatten(value, prefix=""):
    result = {}
    for key, item in value.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(item, dict):
            result.update(flatten(item, path))
        else:
            result[path] = item
    return result


def placeholders(value):
    return {field for _, field, _, _ in string.Formatter().parse(value) if field}


class TranslationCompletenessTests(unittest.TestCase):
    def test_setup_copy_and_abort_reasons(self):
        reasons = {
            "no_devices_found", "auto_discovery_not_supported", "no_matching_discovery",
            "unsupported_add_mode", "unsupported_device_type",
        }
        for path in sorted((ROOT / "translations").glob("*.json")):
            with self.subTest(language=path.stem):
                resources = json.loads(path.read_text(encoding="utf-8"))
                config = resources["config"]
                steps = config["step"]
                for step in ("ecomain_local_confirm", "ecomain_local_setup"):
                    self.assertEqual(
                        placeholders(steps[step]["description"]), {"ecomain_serial", "ecomain_host"}
                    )
                self.assertEqual(
                    placeholders(steps["ecomain_cloud_confirm"]["description"]), {"ecomain_serial"}
                )
                for reason in reasons:
                    self.assertIn(reason, config["abort"])
                    self.assertEqual(config["abort"][reason], config["error"][reason])
                actions = resources["selector"]["flow_action"]["options"]
                if path.stem == "en":
                    self.assertEqual(actions["retry"], "Retry")
                    self.assertEqual(actions["continue"], "Continue")
                    self.assertEqual(
                        steps["reauth_confirm"]["description"],
                        "Sign in again with the same cloud account.",
                    )
                    self.assertEqual(
                        steps["ecomain_local_confirm"]["description"],
                        "- Serial number: {ecomain_serial}\n- Address: {ecomain_host}",
                    )
                    self.assertEqual(
                        steps["ecomain_local_setup"]["description"],
                        "Serial number: {ecomain_serial}\nAddress: {ecomain_host}",
                    )
                    self.assertEqual(
                        steps["ecomain_cloud_confirm"]["description"], "Serial number: {ecomain_serial}"
                    )
                elif path.stem == "zh-Hans":
                    self.assertEqual(actions["retry"], "重试")
                    self.assertEqual(actions["continue"], "下一步")
                    self.assertEqual(
                        steps["reauth_confirm"]["description"], "请使用原云端账号重新登录。"
                    )
                    self.assertEqual(
                        steps["ecomain_local_confirm"]["description"],
                        "- 序列号：{ecomain_serial}\n- 地址：{ecomain_host}",
                    )
                    self.assertEqual(
                        steps["ecomain_local_setup"]["description"],
                        "序列号：{ecomain_serial}\n地址：{ecomain_host}",
                    )
                    self.assertEqual(
                        steps["ecomain_cloud_confirm"]["description"], "序列号：{ecomain_serial}"
                    )

    def test_local_device_feedback(self):
        official_tools = {
            "de": "offiziellen Werkzeugen",
            "en": "official tools",
            "fr": "outils officiels",
            "it": "strumenti ufficiali",
            "pl": "oficjalnymi narzędziami",
            "zh-Hans": "官方工具",
        }
        for path in sorted((ROOT / "translations").glob("*.json")):
            resources = json.loads(path.read_text(encoding="utf-8"))
            for flow in ("config", "options"):
                with self.subTest(language=path.stem, flow=flow):
                    errors = resources[flow]["error"]
                    for hint in ("TCP", "502", "136", "Modbus", "ecoMain", official_tools[path.stem]):
                        self.assertIn(hint, errors["cannot_connect_local"])
                    self.assertNotIn("local_firmware_too_old", errors)

            steps = resources["options"]["step"]
            with self.subTest(language=path.stem, step="channel_device"):
                self.assertNotIn("description", steps["channel_device"])
                self.assertEqual(
                    placeholders(steps["channel_configuration"]["description"]), {"device"}
                )

            if path.stem == "zh-Hans":
                warning = "保存立即生效，返回或取消不会撤销更改。"
                self.assertIn(warning, steps["channel_configuration"]["description"])
                solar = steps["solar_configuration"]
                self.assertEqual(solar["description"], f"选择连接逆变器的通道。{warning}")
                self.assertEqual(solar["data_description"], {
                    "capacity": "请输入整数。",
                    "temperature_coefficient": "参考组件数据表，最多三位小数。",
                })
                errors = resources["options"]["error"]
                self.assertEqual(errors["settings_read_failed"], "无法读取设备设置，请重试。")
                self.assertEqual(errors["settings_write_failed"], "保存失败，已成功的更改仍然有效。")
                self.assertEqual(errors["settings_verify_failed"], "设备设置与所选值不一致，请重试。")

    def test_solar_run_and_result_in_all_locales(self):
        for language in ("de", "en", "fr", "it", "pl", "zh-Hans"):
            with self.subTest(language=language):
                path = ROOT / "translations" / f"{language}.json"
                resources = json.loads(path.read_text(encoding="utf-8"))
                options = resources["options"]
                self.assertIn("solar_calibration_result", options["step"])
                result = options["step"]["solar_calibration_result"]
                self.assertEqual(placeholders(result["description"]), {"comparison"})
                editor = options["step"]["solar_calibration"]
                self.assertEqual(result["data"], {"flow_action": editor["data"]["flow_action"]})
                actions = resources["selector"]["flow_action"]["options"]
                self.assertTrue({"run_calibration", "use_result"} <= actions.keys())
                self.assertTrue({
                    "solar_manual_required", "solar_run_recorder_required",
                    "solar_history_unavailable", "solar_insufficient_history",
                } <= options["error"].keys())
                common = resources["common"]
                for source in ("selected", "current", "previous", "candidate"):
                    self.assertIn(f"solar_{source}_baseline", common)
                    self.assertIn(f"solar_{source}_calibration", common)
                self.assertEqual(placeholders(common["solar_estimated_at"]), {"estimated"})
                errors = options["error"]
                self.assertEqual(common["solar_no_recorder"], errors["solar_recorder_required"])
                self.assertEqual(common["solar_history_unavailable"], errors["solar_history_unavailable"])
                if language == "zh-Hans":
                    self.assertEqual(result["title"], "校准结果")
                    self.assertEqual(actions["run_calibration"], "执行校准")
                    self.assertEqual(actions["use_result"], "使用本次结果")
                    self.assertEqual(errors["solar_manual_required"], "请选择手动校准后再执行。")
                    self.assertEqual(
                        errors["solar_recorder_required"], "无法读取功率历史，自动校准暂不可用。"
                    )
                    self.assertEqual(
                        errors["solar_run_recorder_required"], "无法读取功率历史，暂时无法校准。"
                    )
                    self.assertEqual(errors["solar_history_unavailable"], "暂时无法读取功率历史。")
                    self.assertEqual(
                        errors["solar_insufficient_history"], "有效历史不足，请调整历史数据范围。"
                    )
                if language == "en":
                    self.assertEqual(actions["run_calibration"], "Run Calibration")
                    self.assertEqual(actions["use_result"], "Use This Result")

    def test_solar_calibration_page_and_controls_in_all_locales(self):
        for language in ("de", "en", "fr", "it", "pl", "zh-Hans"):
            with self.subTest(language=language):
                path = ROOT / "translations" / f"{language}.json"
                resources = json.loads(path.read_text(encoding="utf-8"))
                selectors = resources["selector"]
                options = resources["options"]
                step = options["step"]["solar_calibration"]
                self.assertEqual(
                    step["title"], selectors["extra_action"]["options"]["solar_calibration"]
                )
                self.assertEqual(
                    set(step["data"]), {"mode", "period", "since", "clear_since", "flow_action"}
                )
                self.assertEqual(set(step["data_description"]), {"mode", "since"})
                modes = selectors["solar_calibration_mode"]["options"]
                self.assertEqual(list(modes), ["off", "direct", "auto", "manual"])
                self.assertEqual(placeholders(step["description"]), {"status", "history"})
                self.assertEqual(step["description"].split("\n\n")[1:], ["{history}"])
                self.assertFalse(any("Recorder" in value for value in flatten(resources).values()))
                common = resources["common"]
                self.assertNotIn("solar_short", common)
                self.assertNotIn("solar_slope", common)
                self.assertNotIn("solar_offset", common)
                self.assertEqual(common["solar_manual"], modes["manual"])
                self.assertEqual(common["solar_auto"], modes["auto"])
                self.assertEqual(common["solar_direct"], modes["direct"])
                self.assertIn("solar_pending", common)
                self.assertIn("solar_examples", common)
                self.assertEqual(placeholders(common["solar_example"]), {"estimated", "baseline"})
                self.assertEqual(placeholders(common["solar_typical_error"]), {"error"})
                self.assertEqual(placeholders(common["solar_fixed_equal"]), {"saved"})
                self.assertEqual(placeholders(common["solar_fixed"]), {"saved", "effective"})
                self.assertTrue(
                    {"solar_sources_required", "solar_in_use", "solar_recorder_required"}
                    <= options["error"].keys()
                )
                if language == "zh-Hans":
                    self.assertEqual(step["title"], "ecoSolarMonitor 可优化功率")
                    self.assertEqual(step["data"], {
                        "mode": "计算方式",
                        "period": "历史数据周期",
                        "since": "起始时间",
                        "clear_since": "保存时清空起始时间",
                        "flow_action": "操作",
                    })
                    self.assertEqual(modes, {"off": "关闭", "direct": "直接计算",
                                             "auto": "自动校准", "manual": "手动校准"})
                    self.assertEqual(step["data_description"], {
                        "mode": "直接计算显示实际功率比理论功率低多少瓦。手动校准结果不会自动更新。",
                        "since": "留空时使用所选周期内的全部可用数据。",
                    })
                elif language == "en":
                    self.assertEqual(step["data"], {
                        "mode": "Calculation Method",
                        "period": "History Period",
                        "since": "Start Time",
                        "clear_since": "Clear Start Time on Save",
                        "flow_action": "Action",
                    })
                    self.assertEqual(
                        modes, {"off": "Off", "direct": "Direct Calculation",
                                "auto": "Automatic Calibration", "manual": "Manual Calibration"}
                    )
                    self.assertIn("Baseline Power", common["solar_example"])
                    self.assertIn("Typical Error", common["solar_typical_error"])
                    self.assertEqual(step["data_description"], {
                        "mode": (
                            "Direct calculation shows how far actual power falls below estimated power. "
                            "Manual calibration results do not update automatically."
                        ),
                        "since": "Leave blank to use all available data within the selected period.",
                    })

    def test_all_languages_match_source_keys_and_placeholders(self):
        source = flatten(json.loads((ROOT / "strings.json").read_text(encoding="utf-8")))
        paths = sorted((ROOT / "translations").glob("*.json"))
        self.assertIn("it.json", [path.name for path in paths])
        for path in paths:
            with self.subTest(language=path.stem):
                translated = flatten(json.loads(path.read_text(encoding="utf-8")))
                self.assertEqual(source.keys(), translated.keys())
                for key, value in translated.items():
                    with self.subTest(key=key):
                        self.assertIsInstance(value, str)
                        self.assertTrue(value.strip())
                        self.assertEqual(placeholders(source[key]), placeholders(value))

    def test_english_translation_matches_source(self):
        self.assertEqual(
            json.loads((ROOT / "strings.json").read_text(encoding="utf-8")),
            json.loads((ROOT / "translations/en.json").read_text(encoding="utf-8")),
        )

    def test_german_forms_use_informal_or_neutral_address(self):
        path = ROOT / "translations/de.json"
        resources = json.loads(path.read_text(encoding="utf-8"))
        for key, text in flatten(resources).items():
            with self.subTest(key=key):
                self.assertNotRegex(text, r"\b(Sie|Ihnen|Ihr(?:e|en|em|er|es)?)\b")

    def test_extra_entities_match_measurement_labels(self):
        for language, expected_energy in {
            "en": "Active Energy",
            "zh-Hans": "有功电能",
            "de": "Wirkenergie",
            "fr": "Énergie Active",
            "it": "Energia Attiva",
            "pl": "Energia Czynna",
        }.items():
            with self.subTest(language=language):
                path = ROOT / "translations" / f"{language}.json"
                resources = json.loads(path.read_text(encoding="utf-8"))
                selectors = resources["selector"]
                kinds = selectors["extra_entity_source_kind"]["options"]
                measurements = selectors["measurement_types"]["options"]
                actions = selectors["extra_action"]["options"]
                self.assertEqual(kinds["power"], measurements["power"])
                self.assertEqual(kinds["energy"], expected_energy)

                setup = resources["config"]["step"]
                source = setup["extra_entities"]["data"]["extra_entity_source"]
                self.assertEqual(
                    resources["options"]["step"]["extra_transform"]["title"],
                    setup["extra_transform"]["title"],
                )
                for flow in ("config", "options"):
                    with self.subTest(flow=flow):
                        steps = resources[flow]["step"]
                        self.assertEqual(steps["extra_aggregate"]["title"], actions["add_aggregate"])
                        transform = steps["extra_transform"]
                        self.assertEqual(transform["data"]["extra_entity_source"], source)
                        if language == "zh-Hans":
                            self.assertIn("源实体", resources[flow]["error"]["aggregate_sources_required"])

                if language == "en":
                    self.assertEqual(actions["add_transform"], "Add Invert/Absolute Active Power Entity")
                    self.assertEqual(actions["add_aggregate"], "Add Sum/Average Entity")
                    self.assertEqual(setup["extra_transform"]["title"], "Add Active Power Transform Entity")
                    self.assertEqual(source, "Source Active Power Entity")
                    self.assertEqual(setup["reauth_confirm"]["title"], "Reauthenticate Cloud Account")
                elif language == "zh-Hans":
                    self.assertEqual(kinds["power"], "有功功率")
                    self.assertIn("有功功率", actions["add_transform"])
                    self.assertIn("有功功率", setup["extra_transform"]["title"])
                    self.assertIn("有功功率", source)

    def test_shared_measurement_and_formula_copy(self):
        for language in ("de", "en", "fr", "it", "pl", "zh-Hans"):
            path = ROOT / "translations" / f"{language}.json"
            resources = json.loads(path.read_text(encoding="utf-8"))
            actions = resources["selector"]["extra_action"]["options"]
            for flow in ("config", "options"):
                with self.subTest(language=language, flow=flow):
                    steps = resources[flow]["step"]
                    editor = steps["extra_formula"]
                    self.assertNotIn(
                        editor["title"], (actions["add_formula"], actions["edit_formula"])
                    )
                    self.assertNotIn("description", editor)
                    expression = steps["extra_formula_expression"]["description"]
                    self.assertEqual(placeholders(expression), {"variables"})
                    self.assertEqual(expression.count("max(a-b,0)"), 1)
                    self.assertNotIn("(a+b)/2", expression)
                    syntax = expression.replace("max(a-b,0)", "").replace("\n- ", "")
                    for token in ("+", "-", "*", "/", "abs", "min", "max", "round"):
                        self.assertIn(token, syntax)

                    local = steps["measurement_types_local"]["description"]
                    cloud = steps["measurement_types"]["description"]
                    self.assertEqual(placeholders(local), {"firmware_version", "firmware_hint"})
                    self.assertFalse(placeholders(cloud))
                    self.assertTrue(local.endswith(cloud))
                    sources = steps["extra_formula_sources"]["description"]
                    edit = steps["extra_formula_edit"]["description"]
                    if language == "zh-Hans":
                        self.assertEqual(editor["title"], "公式实体设置")
                        self.assertEqual(sources, "请至少选择一个源实体。")
                        self.assertEqual(cloud, "请至少选择一项测量类型。")
                        self.assertEqual(edit, "编辑时需重新填写表达式。更改结果类型需新建公式实体。")
                    elif language == "en":
                        self.assertEqual(editor["title"], "Formula Entity Settings")
                        self.assertEqual(sources, "Select at least one source entity.")
                        self.assertEqual(cloud, "Select at least one measurement type.")
                        self.assertEqual(
                            edit,
                            "Re-enter the expression when editing. "
                            "To change the result type, create a new formula entity.",
                        )

    def test_formula_labels_match_measurements_and_units(self):
        for language, (reactive, cumulative, increment) in {
            "en": ("Reactive Energy", "Cumulative", "1-Minute Increment"),
            "zh-Hans": ("无功电能", "累计量", "每分钟增量"),
            "de": ("Blindenergie", "Kumuliert", "Minuteninkrement"),
            "fr": ("Énergie Réactive", "Cumulée", "Incrément Par Minute"),
            "it": ("Energia Reattiva", "Cumulativa", "Incremento Al Minuto"),
            "pl": ("Energia Bierna", "Skumulowana", "Przyrost Minutowy"),
        }.items():
            with self.subTest(language=language):
                path = ROOT / "translations" / f"{language}.json"
                resources = json.loads(path.read_text(encoding="utf-8"))
                selectors = resources["selector"]
                measurements = selectors["measurement_types"]["options"]
                solar = selectors["solar_measurement_types"]["options"]
                results = selectors["extra_formula_result_type"]["options"]
                energy = selectors["extra_entity_source_kind"]["options"]["energy"]
                self.assertEqual(results["energy"], f"{energy} (Wh)")
                self.assertEqual(results["reactive_energy"], f"{reactive} (varh)")
                self.assertEqual(results["power_factor"], measurements["power_factor"])
                if language == "en":
                    self.assertEqual(results["number"], "Number (No Unit)")
                elif language == "zh-Hans":
                    self.assertEqual(results["number"], "数值（无单位）")
                for key, unit in {
                    "power": "W",
                    "apparent_energy": "VAh",
                    "apparent_power": "VA",
                    "reactive_power": "var",
                    "voltage": "V",
                    "current": "A",
                    "frequency": "Hz",
                }.items():
                    self.assertEqual(results[key], f"{measurements[key]} ({unit})")

                for flow in ("config", "options"):
                    with self.subTest(flow=flow):
                        steps = resources[flow]["step"]
                        sources = steps["extra_formula_sources"]["data"]
                        for key in results.keys() - {"energy", "reactive_energy", "number"}:
                            self.assertEqual(sources[f"extra_formula_sources_{key}"], results[key])
                        for key, measurement, unit in (
                            ("irradiance", "solar_irradiance", "W/m²"),
                            ("temperature", "solar_module_temperature", "°C"),
                            ("tilt_angle", "solar_tilt_angle", "°"),
                            ("performance_ratio", "solar_performance_ratio", "%"),
                        ):
                            self.assertEqual(
                                sources[f"extra_formula_sources_{key}"],
                                f"{solar[measurement]} ({unit})",
                            )
                        for key, label, qualifier, unit in (
                            ("energy", energy, cumulative, "Wh"),
                            ("reactive_energy", reactive, cumulative, "varh"),
                            ("energy_delta", energy, increment, "Wh"),
                        ):
                            expected = (
                                f"{label}（{qualifier}，{unit}）" if language == "zh-Hans"
                                else f"{label} ({qualifier}, {unit})"
                            )
                            self.assertEqual(sources[f"extra_formula_sources_{key}"], expected)

    def test_retired_channel_phases_label_is_absent(self):
        source = json.loads((ROOT / "strings.json").read_text(encoding="utf-8"))
        self.assertNotIn("channel_phases", source["selector"]["extra_action"]["options"])

    def test_local_options_share_controls(self):
        for path in sorted((ROOT / "translations").glob("*.json")):
            resources = json.loads(path.read_text(encoding="utf-8"))
            steps = resources["options"]["step"]
            manual = steps["init"]
            for step in ("ecomain_auto_options", "ecomain_local_options"):
                with self.subTest(language=path.stem, step=step):
                    self.assertIn(step, list(steps))
                    local = steps[step]
                    self.assertEqual(local["title"], manual["title"])
                    self.assertEqual(local["data"], manual["data"])

    def test_device_settings_share_local_title_and_polling_labels(self):
        labels = {
            "en": ("Modbus Polling Interval", "second", "seconds"),
            "zh-Hans": ("Modbus 轮询间隔", "秒", "秒"),
            "de": ("Modbus-Abfrageintervall", "Sekunde", "Sekunden"),
            "fr": ("Intervalle d’interrogation Modbus", "seconde", "secondes"),
            "it": ("Intervallo di polling Modbus", "secondo", "secondi"),
            "pl": ("Interwał odpytywania Modbus", "sekunda", "sekund"),
        }
        for path in (ROOT / "strings.json", *sorted((ROOT / "translations").glob("*.json"))):
            with self.subTest(language=path.stem):
                label, singular, plural = labels["en" if path.stem == "strings" else path.stem]
                resources = json.loads(path.read_text(encoding="utf-8"))
                setup = resources["config"]["step"]["ecomain_local_setup"]
                options = resources["options"]["step"]
                cloud = options["ecomain_cloud_options"]
                self.assertNotEqual(setup["title"], cloud["title"])
                for key in ("modbus_polling", "local_update_interval"):
                    self.assertNotIn(key, cloud["data"])
                for step in (
                    setup, options["init"], options["ecomain_auto_options"], options["ecomain_local_options"]
                ):
                    self.assertEqual(setup["title"], step["title"])
                    self.assertNotIn("modbus_polling", step["data"])
                    self.assertNotIn("modbus_polling", step.get("sections", {}))
                    self.assertEqual(label, step["data"]["local_update_interval"])
                self.assertEqual(
                    {"1": f"1 {singular}", **{n: f"{n} {plural}" for n in ("5", "10", "30", "60")}},
                    resources["selector"]["local_update_interval"]["options"],
                )
                if path.stem == "zh-Hans":
                    self.assertEqual("设备设置", setup["title"])
