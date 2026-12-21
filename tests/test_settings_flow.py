"""Commission hardware with actual schemas and an in-memory Modbus transport."""

from datetime import UTC, datetime
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

import voluptuous as vol

from flow_test_support import load_flow, submit_values
from test_ecomain_settings import PhaseOnlyTransport, Transport


class SettingsFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        ConfigFlow = load_flow(self)
        from homeassistant.util import dt as dt_util
        from custom_components.enecess.clients.modbus import EnecessModbusClient

        self.transport = Transport()
        self.transport.values[3009] = 140
        client = EnecessModbusClient("fictional.invalid", 502)
        client._client = self.transport
        self.client = client
        entry = SimpleNamespace(
            entry_id="fictional-settings-flow",
            data={
                "device_type": "ecomain",
                "mode": "manual",
                "ecomain_firmware_version": 140,
                "ecomain_serial": "FICTIONAL-SETTINGS-001",
                "ecomain_selected_slaves": [1, 4],
            },
            options={},
            runtime_data=SimpleNamespace(modbus_client=client),
        )
        self.changed_at = datetime(2026, 6, 4, 10, 15, tzinfo=UTC)
        self.enterContext(patch.object(dt_util, "utcnow", return_value=self.changed_at, create=True))
        self.updates = []

        def update(entry, *, options):
            self.updates.append(options)
            entry.options = options

        self.flow = ConfigFlow.async_get_options_flow(entry)
        self.flow.hass = SimpleNamespace(config_entries=SimpleNamespace(async_update_entry=update))
        self.flow._available_slaves = ["1", "2", "4"]
        self.flow._async_refresh_available_slaves = AsyncMock(return_value=None)

    async def submit(self, result, **values):
        return await getattr(self.flow, "async_step_" + result["step_id"])(
            submit_values(result, values)
        )

    async def open(self, action):
        result = await self.flow.async_step_init()
        offered = next(
            value.config["options"]
            for key, value in result["data_schema"].schema.items()
            if str(key) == "extra_action"
        )
        self.assertIn(action, offered)
        return await self.submit(result, extra_action=action)

    def assert_visible_errors(self, result):
        self.assertTrue(
            set(result["errors"]) <= {"base", *map(str, result["data_schema"].schema)}
        )

    async def test_firmware_139_opens_native_phase_only_editor_without_ct_io(self):
        self.client._client = self.transport = PhaseOnlyTransport()
        self.transport.values.update({3009: 139, 2039: 0x8003})
        self.flow._firmware_version = 139
        self.flow._entry.data["ecomain_selected_slaves"] = [3, 4]
        self.flow._options["ecomain_selected_slaves"] = [3, 4]
        self.flow._available_slaves = ["3", "4"]

        picker = await self.open("channel_configuration")
        self.assertEqual(picker["step_id"], "channel_device")
        editor = await self.submit(picker, channel_device="3")
        self.assertEqual(editor["step_id"], "channel_configuration")
        self.assertEqual(editor["errors"], {})
        groups = [
            (key, field) for key, field in editor["data_schema"].schema.items()
            if str(key).startswith("channel_")
        ]
        self.assertEqual(len(groups), 10)
        for marker, field in groups:
            self.assertEqual(list(map(str, field.schema.schema)), ["phase"])
            self.assertEqual(
                marker.default(), {} if str(marker) == "channel_10" else {"phase": "L1"}
            )
        self.assertEqual(
            self.transport.commands, [("read", 3009, 1, 255), ("read", 2030, 10, 255)]
        )

        self.transport.commands.clear()
        result = await self.submit(editor, channel_10={"phase": "L3"})
        self.assertEqual(result["step_id"], "init")
        self.assertEqual(self.transport.values[2039], 2)
        self.assertEqual(
            self.transport.commands,
            [("read", 3009, 1, 255), ("read", 2030, 10, 255),
             ("write", 2039, 2, 255), ("read", 2039, 1, 255)],
        )

        picker = await self.submit(result, extra_action="channel_configuration")
        editor = await self.submit(picker, channel_device="3")
        self.transport.commands.clear()
        result = await self.submit(editor)
        self.assertEqual(result["step_id"], "init")
        self.assertEqual(
            self.transport.commands, [("read", 3009, 1, 255), ("read", 2030, 10, 255)]
        )

    async def test_channel_capability_downgrade_discards_transformer_drafts(self):
        editor = await self.submit(await self.open("channel_configuration"), channel_device="0")
        self.transport.values[3009] = 139
        self.transport.fail_writes.add(2000)
        self.transport.commands.clear()
        editor = await self.submit(editor, channel_1={"phase": "L3", "transformer": "100"})
        self.assertEqual(editor["errors"], {"channel_1": "settings_phase_write_failed"})
        self.assertEqual(
            editor["data_schema"]({})["channel_1"], {"phase": "L3"}
        )
        self.assertEqual(
            self.transport.commands,
            [("read", 3009, 1, 255), ("read", 2000, 10, 255), ("write", 2000, 2, 255)],
        )
        self.transport.fail_writes.clear()
        self.transport.values[3009] = 140
        self.transport.commands.clear()
        editor = await self.submit(editor)
        self.assertEqual(editor["step_id"], "channel_configuration")
        self.assertEqual(editor["data_schema"]({})["channel_1"], {"phase": "L3", "transformer": "30"})
        self.assertTrue(all(command[0] == "read" for command in self.transport.commands))
        result = await self.submit(editor)
        self.assertEqual(result["step_id"], "init")
        self.assertEqual(self.transport.values[2043], 30)

    async def test_channel_save_stops_when_firmware_recheck_fails(self):
        editor = await self.submit(await self.open("channel_configuration"), channel_device="0")
        self.transport.fail_reads.add(3009)
        self.transport.commands.clear()
        editor = await self.submit(editor, channel_1={"phase": "L3", "transformer": "100"})
        self.assertEqual(editor["errors"], {"base": "settings_read_failed"})
        self.assertEqual(self.transport.commands, [("read", 3009, 1, 255)])
        self.transport.fail_reads.clear()
        result = await self.submit(editor)
        self.assertEqual(result["step_id"], "init")
        self.assertEqual((self.transport.values[2000], self.transport.values[2043]), (2, 100))

    async def test_channel_device_choices_and_ten_native_sections(self):
        self.transport.values.update({2000: 2, 2043: 100})
        result = await self.open("channel_configuration")
        fields = {
            str(key): value for key, value in result["data_schema"].schema.items()
        }
        self.assertEqual(fields["channel_device"].config["options"], ["0", "1"])
        result = await self.submit(result, channel_device="0")
        fields = {
            str(key): value for key, value in result["data_schema"].schema.items()
        }
        self.assertEqual(
            list(fields),
            [
                *[f"channel_{n}" for n in range(1, 11)],
                "flow_action",
            ],
        )
        for n in range(1, 11):
            marker = next(
                key for key in result["data_schema"].schema if str(key) == f"channel_{n}"
            )
            self.assertIsInstance(marker, vol.Required)
            self.assertEqual(
                marker.default(),
                {"phase": "L3", "transformer": "100"}
                if n == 1
                else {"phase": "L1", "transformer": "30"},
            )
            section = fields[f"channel_{n}"]
            self.assertTrue(section.options["collapsed"])
            self.assertTrue(
                all(isinstance(key, vol.Required) for key in section.schema.schema)
            )
            controls = {str(key): value for key, value in section.schema.schema.items()}
            self.assertEqual(controls["phase"].config["options"], ["L1", "L2", "L3"])
            self.assertEqual(controls["transformer"].config["options"], ["30", "100"])
            self.assertEqual(controls["phase"].config["mode"], "dropdown")
        result = await self.submit(result, flow_action="back")
        result = await self.submit(result, channel_device="1")
        self.assertEqual(
            list(map(str, result["data_schema"].schema)),
            [*[f"channel_{n}" for n in range(1, 11)], "flow_action"],
        )

    async def test_channel_unknown_choices_require_explicit_valid_selection(self):
        self.transport.values.update({2000: 3, 2043: 0})
        result = await self.open("channel_configuration")
        result = await self.submit(result, channel_device="0")
        marker, section = next(
            (key, value)
            for key, value in result["data_schema"].schema.items()
            if str(key) == "channel_1"
        )
        self.assertEqual(marker.default(), {})
        self.assertTrue(
            all(
                isinstance(key, vol.Optional) and key.default is vol.UNDEFINED
                for key in section.schema.schema
            )
        )
        self.assertEqual(result["data_schema"]({})["channel_1"], {})
        self.transport.commands.clear()
        result = await self.flow.async_step_channel_configuration(
            {"flow_action": "save"}
        )
        self.assertEqual(result["errors"], {"channel_1": "invalid_input"})
        self.assertEqual(self.transport.commands, [])
        result = await self.submit(
            result, channel_1={"phase": "L3", "transformer": "100"}
        )
        self.assertEqual(result["step_id"], "init")
        self.assertEqual(
            [self.transport.values[a] for a in (2000, 2043)], [2, 100]
        )

    async def test_channel_blank_and_null_choices_are_rejected_before_io(self):
        result = await self.open("channel_configuration")
        result = await self.submit(result, channel_device="0")
        for field in ("phase", "transformer"):
            for value in ("", None):
                with self.subTest(field=field, value=value):
                    self.transport.commands.clear()
                    result = await self.flow.async_step_channel_configuration(
                        {
                            "channel_1": {
                                "phase": "L3", "transformer": "100", field: value
                            },
                            "flow_action": "save",
                        }
                    )
                    self.assertEqual(result["errors"], {"channel_1": "invalid_input"})
                    self.assertEqual(self.transport.commands, [])
                    marker = next(
                        key
                        for key in result["data_schema"].schema
                        if str(key) == "channel_1"
                    )
                    self.assertEqual(
                        marker.default(),
                        {"transformer": "100"}
                        if field == "phase"
                        else {"phase": "L3"},
                    )
                    self.assertNotIn(field, result["data_schema"]({})["channel_1"])

    async def test_raw_channel_navigation_bypasses_incomplete_draft_validation(self):
        self.transport.values.update({2000: 3, 2043: 0})
        result = await self.open("channel_configuration")
        result = await self.submit(result, channel_device="0")
        for action in ("back", "cancel"):
            self.transport.commands.clear()
            result = await self.flow.async_step_channel_configuration(
                {
                    "channel_1": {"phase": None, "transformer": ""},
                    "flow_action": action,
                }
            )
            self.assertEqual(self.transport.commands, [])
            self.assertEqual(
                result["step_id"], "channel_device" if action == "back" else "init"
            )
            if action == "back":
                result = await self.submit(result, channel_device="0")

    async def test_channel_partial_retry_retains_targets_and_reports_visible_groups(
        self,
    ):
        result = await self.open("channel_configuration")
        result = await self.submit(result, channel_device="0")
        self.transport.fail_writes.add(2000)
        self.transport.ignore_writes.add(2052)
        result = await self.submit(
            result,
            channel_1={"phase": "L2", "transformer": "100"},
            channel_10={"phase": "L3", "transformer": "100"},
        )
        self.assertEqual(
            result["errors"],
            {
                "channel_1": "settings_phase_write_failed",
                "channel_10": "settings_transformer_verify_failed",
            },
        )
        self.assert_visible_errors(result)
        self.assertEqual(
            submit_values(result, {})["channel_1"],
            {"phase": "L2", "transformer": "100"},
        )
        self.assertEqual(
            next(
                key for key in result["data_schema"].schema if str(key) == "channel_1"
            ).default(),
            {"phase": "L2", "transformer": "100"},
        )
        self.transport.fail_writes.clear()
        self.transport.ignore_writes.clear()
        self.transport.commands.clear()
        result = await self.submit(result)
        self.assertEqual(result["step_id"], "init")
        self.assertEqual(
            [c[1] for c in self.transport.commands if c[0] == "write"], [2000, 2052]
        )

    async def test_channel_back_keeps_nested_values_and_changed_device_discards_them(
        self,
    ):
        result = await self.open("channel_configuration")
        result = await self.submit(result, channel_device="0")
        self.transport.commands.clear()
        result = await self.submit(
            result, channel_1={"phase": "L3", "transformer": "100"}, flow_action="back"
        )
        self.assertEqual(self.transport.commands, [])
        result = await self.submit(result, channel_device="0")
        self.assertEqual(
            submit_values(result, {})["channel_1"],
            {"phase": "L3", "transformer": "100"},
        )
        self.assertEqual(
            next(
                key for key in result["data_schema"].schema if str(key) == "channel_1"
            ).default(),
            {"phase": "L3", "transformer": "100"},
        )
        result = await self.submit(result, flow_action="back")
        result = await self.submit(result, channel_device="1")
        self.assertEqual(
            submit_values(result, {})["channel_1"], {"phase": "L1", "transformer": "30"}
        )

    async def test_initial_channel_read_retry_reads_without_writing(self):
        self.transport.fail_reads.add(2043)
        result = await self.open("channel_configuration")
        result = await self.submit(result, channel_device="0")
        self.assertEqual(result["errors"], {"base": "settings_read_failed"})
        self.assertEqual(list(map(str, result["data_schema"].schema)), ["flow_action"])
        self.transport.fail_reads.clear()
        result = await self.submit(result)
        self.assertFalse(result["errors"])
        self.assertTrue(all(c[0] == "read" for c in self.transport.commands))

    async def test_solar_uses_master_and_includes_online_unselected_sub_groups(self):
        self.flow._channel_device = 1
        self.flow._available_slaves = ["2"]
        result = await self.open("solar_configuration")
        self.assertEqual(result["step_id"], "solar_configuration")
        fields = {
            str(key): value for key, value in result["data_schema"].schema.items()
        }
        self.assertEqual(
            list(fields),
            [
                "capacity",
                "temperature_coefficient",
                "inverter_channels_0",
                "inverter_channels_2",
                "flow_action",
            ],
        )
        self.assertEqual(
            fields["capacity"].config,
            {
                "min": 0,
                "max": 4294967295,
                "step": 1,
                "mode": "box",
                "unit_of_measurement": "W",
            },
        )
        self.assertEqual(
            fields["temperature_coefficient"].config["unit_of_measurement"], "%/°C"
        )
        self.transport.values.update({2210: 1, 2230: 1})
        result = await self.submit(
            result,
            capacity=123456.0,
            temperature_coefficient=-0.4,
            inverter_channels_0=["1", "10"],
            inverter_channels_2=["3"],
        )
        self.assertEqual(result["step_id"], "init")
        self.assertEqual(
            [
                self.transport.values[a]
                for a in (5000, 5001, 5002, 2200, 2209, 2222, 2210, 2230)
            ],
            [57920, 1, 0xFE70, 1, 1, 1, 1, 1],
        )
        self.assertFalse(any(2230 <= c[1] <= 2239 for c in self.transport.commands))
        self.assertFalse(any(2210 <= c[1] <= 2219 for c in self.transport.commands))
        self.assertFalse(any(2100 <= c[1] <= 2139 for c in self.transport.commands))
        self.assertEqual(
            [c for c in self.transport.commands if 2200 <= c[1] <= 2239],
            [
                ("read", 2200, 10, 255),
                ("read", 2220, 10, 255),
                ("read", 2200, 10, 255),
                ("read", 2220, 10, 255),
                ("write", 2200, 1, 255),
                ("read", 2200, 1, 255),
                ("write", 2209, 1, 255),
                ("read", 2209, 1, 255),
                ("write", 2222, 1, 255),
                ("read", 2222, 1, 255),
            ],
        )

    async def test_numeric_boundary_rejects_fraction_and_precision_without_io(self):
        result = await self.open("solar_configuration")
        for field, value in [
            ("capacity", 1.5),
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
                self.assert_visible_errors(result)

    async def test_solar_temperature_change_records_a_start_even_when_disabled(self):
        editor = await self.open("solar_configuration")
        menu = await self.submit(editor)
        self.assertEqual(self.updates, [])
        editor = await self.submit(menu, extra_action="solar_configuration")
        self.transport.fail_writes.add(5002)
        editor = await self.submit(editor, temperature_coefficient=-0.4)
        self.assertEqual(editor["errors"], {"temperature_coefficient": "settings_write_failed"})
        self.assertEqual(self.updates, [])
        self.transport.fail_writes.clear()
        menu = await self.submit(editor)
        self.assertEqual(menu["step_id"], "init")
        self.assertEqual(len(self.updates), 1)
        calibration = self.updates[0]["solar_calibration"]
        self.assertEqual(calibration["since"], self.changed_at.isoformat())
        self.assertEqual(calibration.get("mode", "off"), "off")
        self.assertEqual(self.flow._options["solar_calibration"], calibration)

    async def test_solar_partial_retry_uses_retained_targets_and_fresh_current_values(
        self,
    ):
        result = await self.open("solar_configuration")
        self.transport.fail_writes.add(5000)
        self.transport.ignore_writes.add(2220)
        result = await self.submit(
            result,
            capacity=100,
            temperature_coefficient=-0.4,
            inverter_channels_2=["1", "10"],
        )
        self.assertEqual(
            result["errors"],
            {
                "capacity": "settings_write_failed",
                "inverter_channels_2": "settings_verify_failed",
            },
        )
        self.assert_visible_errors(result)
        self.assertEqual(submit_values(result, {})["capacity"], 100)
        self.transport.fail_writes.clear()
        self.transport.ignore_writes.clear()
        self.transport.commands.clear()
        result = await self.submit(result)
        self.assertEqual(result["step_id"], "init")
        self.assertEqual(
            [c[1] for c in self.transport.commands if c[0] != "read"], [5000, 2220]
        )

    async def test_solar_read_failure_retry_only_reads_and_cancel_has_no_io(self):
        self.transport.fail_reads.add(2220)
        result = await self.open("solar_configuration")
        self.assertEqual(result["errors"], {"base": "settings_read_failed"})
        self.assertEqual(list(map(str, result["data_schema"].schema)), ["flow_action"])
        self.transport.fail_reads.clear()
        result = await self.submit(result)
        self.assertFalse(result["errors"])
        self.assertTrue(all(c[0] == "read" for c in self.transport.commands))
        for action in ("back", "cancel"):
            self.transport.commands.clear()
            result = await self.submit(result, capacity=123, flow_action=action)
            self.assertEqual(result["step_id"], "init")
            self.assertEqual(self.transport.commands, [])
            self.assertEqual(self.updates, [])
            result = await self.submit(result, extra_action="solar_configuration")

    async def test_fresh_firmware_and_cloud_gates_prevent_new_settings_io(self):
        result = await self.open("solar_configuration")
        self.transport.values[3009] = 139
        self.transport.commands.clear()
        result = await self.submit(result, capacity=123)
        self.assertEqual(result["errors"], {"base": "settings_firmware_too_old"})
        self.assertEqual(self.transport.commands, [("read", 3009, 1, 255)])
        self.flow._entry.data["mode"] = "cloud"
        self.transport.commands.clear()
        self.assertTrue(
            callable(getattr(self.flow, "async_step_channel_configuration", None))
        )
        result = await self.flow.async_step_channel_configuration()
        self.assertEqual(result["reason"], "settings_unavailable")
        self.assertEqual(self.transport.commands, [])
