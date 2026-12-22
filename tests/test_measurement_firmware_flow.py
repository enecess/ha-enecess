"""Verify firmware details and conditional upgrade guidance on measurement forms."""

import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from flow_test_support import load_flow, submit_values


class MeasurementFirmwareFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ConfigFlow = load_flow(self)

    async def test_local_versions_cloud_and_navigation_in_both_flows(self):
        for options in (False, True):
            for mode, version, show_hint in (
                ("manual", 136, True),
                ("manual", 138, True),
                ("manual", 139, False),
                ("auto", 140, False),
                ("manual", 141, False),
                ("manual", None, False),
                ("cloud", None, False),
                ("cloud", 136, False),
            ):
                with self.subTest(options=options, mode=mode, version=version):
                    cloud = mode == "cloud"
                    step = "measurement_types" if cloud else "measurement_types_local"
                    data = {
                        "device_type": "ecomain",
                        "mode": mode,
                        "ecomain_serial": "FICTIONAL-FIRMWARE-001",
                        "ecomain_firmware_version": version,
                    }
                    if options:
                        flow = self.ConfigFlow.async_get_options_flow(
                            SimpleNamespace(data=data, options={}, entry_id="firmware")
                        )
                        home = await flow._show_options_menu()
                    else:
                        flow = self.ConfigFlow()
                        flow._entry_data = data
                        home = await flow.async_step_extra_entities()
                    flow.context = {"language": "zh-Hans"}
                    initial = await flow.async_step_measurement_types()
                    self.assertEqual(initial["data_schema"]({})["flow_action"], "save")
                    handler = getattr(flow, "async_step_" + step)
                    result = await handler(
                        submit_values(initial, {"measurement_types": []})
                    )
                    self.assertEqual(
                        result["errors"]["base"], "no_measurements_selected"
                    )
                    for page in (initial, result):
                        self.assertEqual(page["step_id"], step)
                        self.assertNotIn(
                            "firmware_upgrade_hint", page["data_schema"].schema
                        )
                        placeholders = page.get("description_placeholders") or {}
                        if cloud:
                            self.assertEqual(placeholders, {})
                            continue
                        self.assertEqual(
                            placeholders["firmware_version"], "—" if version is None else str(version)
                        )
                        self.assertEqual(
                            placeholders["firmware_hint"],
                            "\n\n更多测量类型需升级至固件 139 或以上。" if show_hint else "",
                        )
                    result = await handler(
                        submit_values(result, {"measurement_types": ["power"]})
                    )
                    self.assertEqual(result["step_id"], home["step_id"])
                    result = await flow.async_step_measurement_types()
                    result = await handler(
                        submit_values(result, {"flow_action": "back"})
                    )
                    self.assertEqual(result["step_id"], home["step_id"])

    async def test_upgrade_hint_defaults_to_host_language(self):
        flow = self.ConfigFlow()
        flow.context = {}
        flow.hass.config.language = "de"
        flow._entry_data = {"mode": "manual", "ecomain_firmware_version": 138}
        result = await flow.async_step_measurement_types()
        self.assertEqual(
            result["description_placeholders"].get("firmware_hint"),
            "\n\nAktualisiere auf Firmware 139 oder neuer, um weitere Messgrößen zu nutzen.",
        )

    def test_upgrade_hint_is_local_description_copy(self):
        path = (
            Path(__file__).resolve().parents[1]
            / "custom_components/enecess/translations/zh-Hans.json"
        )
        data = json.loads(path.read_text(encoding="utf-8"))
        for section in ("config", "options"):
            steps = data[section]["step"]
            local = steps["measurement_types_local"]
            cloud = steps["measurement_types"]
            self.assertIn("{firmware_version}{firmware_hint}", local["description"])
            self.assertNotIn("139", local["description"])
            self.assertNotIn("firmware_upgrade_hint", local["data"])
            self.assertNotIn("固件", cloud["description"])
            self.assertNotIn("{firmware_hint}", cloud["description"])
        self.assertEqual(
            data["common"]["firmware_upgrade_hint"],
            "更多测量类型需升级至固件 139 或以上。",
        )
