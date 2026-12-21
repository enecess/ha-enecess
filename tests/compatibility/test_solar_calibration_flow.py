"""Verify native options flow, selector serialization and translated choices."""

from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from homeassistant.helpers.data_entry_flow import FlowManagerResourceView
from homeassistant.util import dt as dt_util

from custom_components.enecess.config_flow import ConfigFlow
from custom_components.enecess.ecomain.solar import history
import test_runtime as runtime_fixture


class SolarCalibrationFlowTests(runtime_fixture.RealHARuntimeFixture):
    async def test_native_clear_discards_suggested_datetime(self):
        self.register_integration()
        self.hass.config.language = "en"
        entry = self.make_entry("local")
        original = {"mode": "auto", "period": "7", "since": "2026-12-18T06:30:00+00:00"}
        entries = self.hass.config_entries
        entries.async_update_entry(
            entry,
            data={**entry.data, "ecomain_firmware_version": 140},
            options={"ecomain_selected_slaves": [4], "solar_calibration": original.copy()},
        )
        self.enterContext(patch.object(dt_util, "DEFAULT_TIME_ZONE", ZoneInfo("Asia/Shanghai")))
        self.enterContext(patch.object(history, "recorder_retention", return_value=history.Retention(10, True)))
        self.enterContext(
            patch("homeassistant.config_entries._async_get_flow_handler", AsyncMock(return_value=ConfigFlow))
        )
        self.enterContext(
            patch(
                "custom_components.enecess.flows.options.EnecessOptionsFlow._async_refresh_available_slaves",
                AsyncMock(return_value=None),
            )
        )
        manager = entries.options
        menu = await manager.async_init(entry.entry_id, context={"language": "zh-Hans"})
        flow_id = menu["flow_id"]
        self.assertIn("solar_calibration", menu["data_schema"].schema["extra_action"].config["options"])
        page = await manager.async_configure(flow_id, {"extra_action": "solar_calibration"})

        view = FlowManagerResourceView(None)
        fields = view._prepare_result_json(page)["data_schema"]
        self.assertEqual([item["name"] for item in fields],
                         ["mode", "period", "since", "clear_since", "flow_action"])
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
        await manager.async_configure(flow_id, {"since": "2026-12-20 07:30:00"})
        await manager.async_configure(flow_id, {"extra_action": "finish"})
        self.assertEqual(entry.options["solar_calibration"]["since"], "2026-12-19T23:30:00+00:00")
        self.mocks["read_holding_registers"].assert_not_called()
