"""Follow complete options journeys through their displayed form schemas."""

import types
import unittest
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import voluptuous as vol

from flow_test_support import load_flow, submit_values

OPTIONS_STEPS = {
    "manual": "init",
    "auto": "ecomain_auto_options",
    "cloud": "ecomain_cloud_options",
    "local": "ecomain_local_options",
    None: "ecomain_local_options",
}


class OptionsJourneyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ConfigFlow = load_flow(self)
        from custom_components.enecess.clients import modbus

        self.modbus = modbus
        self.remove_deselected = self.enterContext(
            patch("custom_components.enecess.flows.options.async_remove_deselected_entries")
        )

    def options_flow(self, *, selected=(1,), mode="manual", firmware=139, interval=None):
        entry = types.SimpleNamespace(
            data={"device_type": "ecomain", "mode": mode, "ecomain_host": "192.0.2.1",
                  "ecomain_serial": "TEST-OPTIONS-JOURNEY", "ecomain_firmware_version": firmware},
            options={"ecomain_selected_slaves": list(selected),
                     "measurement_types": ["power", "energy_forward"]}, entry_id="offline-options")
        if mode is None:
            del entry.data["mode"]
        if interval is not None:
            entry.options["local_update_interval"] = interval
        flow = self.ConfigFlow.async_get_options_flow(entry)
        flow._available_slaves = ["1", "2"]
        flow._async_refresh_available_slaves = AsyncMock(return_value=None)
        flow.hass = object()
        self.remove_deselected.reset_mock()
        flow._update_entry_data = Mock()
        return flow

    async def submit(self, flow, result, **values):
        return await getattr(flow, "async_step_" + result["step_id"])(submit_values(result, values))

    async def test_local_options_offer_polling_intervals_in_auto_manual_and_legacy_entries(self):
        for mode in ("auto", "manual", None):
            with self.subTest(mode=mode):
                flow = self.options_flow(mode=mode)
                result = await flow.async_step_init()
                fields = result["data_schema"].schema
                self.assertEqual(
                    ["ecomain_selected_slaves", "local_update_interval", "extra_action"],
                    list(map(str, fields)),
                )
                interval = next(key for key in fields if str(key) == "local_update_interval")
                self.assertIsInstance(interval, vol.Required)
                select = fields[interval].config
                self.assertEqual(["1", "5", "10", "30", "60"], select["options"])
                self.assertEqual("dropdown", select["mode"])
                self.assertEqual("local_update_interval", select["translation_key"])
                self.assertEqual("5", result["data_schema"]({})["local_update_interval"])

    async def test_local_polling_interval_rejects_unoffered_value(self):
        flow = self.options_flow()
        result = await flow.async_step_init()
        self.assertIn("local_update_interval", result["data_schema"]({}))
        with self.assertRaises(vol.Invalid) as error:
            await self.submit(flow, result, local_update_interval="2")
        self.assertEqual(["local_update_interval"], error.exception.path)

    async def test_local_polling_intervals_save_integer_seconds(self):
        for choice in ("1", "5", "10", "30", "60"):
            with self.subTest(choice=choice):
                flow = self.options_flow(interval=10 if choice == "30" else 30)
                result = await flow.async_step_init()
                self.assertIn("local_update_interval", result["data_schema"]({}))
                result = await self.submit(flow, result, local_update_interval=choice)
                self.assertEqual("create_entry", result["type"])
                saved = result["data"]["local_update_interval"]
                self.assertIs(type(saved), int)
                self.assertEqual(int(choice), saved)
                self.assertNotIn("modbus_polling", result["data"])

    async def test_default_local_polling_interval_can_remain_implicit(self):
        flow = self.options_flow()
        result = await flow.async_step_init()
        self.assertEqual("5", result["data_schema"]({}).get("local_update_interval"))
        result = await self.submit(flow, result)
        self.assertEqual("create_entry", result["type"])
        self.assertNotIn("local_update_interval", result["data"])

    async def test_offline_legacy_firmware_can_save_polling_interval(self):
        flow = self.options_flow(firmware=136, selected=(1, 2))
        del flow._async_refresh_available_slaves
        with patch.object(
            self.modbus.EnecessModbusClient, "read_holding_registers", AsyncMock(side_effect=OSError)
        ):
            result = await flow.async_step_init()
        self.assertEqual({"base": "cannot_connect_local"}, result["errors"])
        defaults = result["data_schema"]({})
        self.assertEqual("5", defaults.get("local_update_interval"))
        self.assertEqual(["1", "2"], defaults["ecomain_selected_slaves"])
        result = await self.submit(flow, result, local_update_interval="10")
        self.assertEqual("create_entry", result["type"])
        self.assertEqual(10, result["data"]["local_update_interval"])
        self.assertEqual([1, 2], result["data"]["ecomain_selected_slaves"])

    async def test_cancel_from_options_menu_discards_polling_interval_draft(self):
        flow = self.options_flow(interval=30)
        result = await flow.async_step_init()
        self.assertEqual("30", result["data_schema"]({}).get("local_update_interval"))
        result = await self.submit(
            flow, result, local_update_interval="60", extra_action="measurement_types"
        )
        self.assertEqual("measurement_types_local", result["step_id"])
        result = await self.submit(flow, result, measurement_types=["power"])
        self.assertEqual("init", result["step_id"])
        self.assertEqual("60", result["data_schema"]({})["local_update_interval"])
        result = await self.submit(flow, result, extra_action="cancel")
        self.assertEqual("abort", result["type"])
        self.assertEqual("user_cancelled", result["reason"])
        self.assertEqual(30, flow._entry.options["local_update_interval"])
        flow._update_entry_data.assert_not_called()

    async def test_polling_interval_survives_rejected_child_removal_until_finish(self):
        for cancel in (False, True):
            with self.subTest(cancel=cancel):
                flow = self.options_flow(interval=5)
                result = await flow.async_step_init()
                result = await self.submit(flow, result, extra_action="add_transform")
                result = await self.submit(
                    flow, result, extra_entity_name="Sub absolute",
                    extra_entity_operation="absolute", extra_entity_source="sub1_ch1_power_rt",
                )
                result = await self.submit(
                    flow, result, ecomain_selected_slaves=[],
                    local_update_interval="30", extra_action="finish",
                )
                self.assertEqual({"base": "slave_in_use"}, result["errors"])
                self.assertEqual("30", result["data_schema"]({})["local_update_interval"])
                self.assertEqual(5, flow._entry.options["local_update_interval"])
                self.remove_deselected.assert_not_called()
                flow._update_entry_data.assert_not_called()

                if cancel:
                    result = await self.submit(flow, result, extra_action="cancel")
                    self.assertEqual("abort", result["type"])
                    self.assertEqual("user_cancelled", result["reason"])
                    self.assertEqual(5, flow._entry.options["local_update_interval"])
                    flow._update_entry_data.assert_not_called()
                else:
                    result = await self.submit(flow, result, ecomain_selected_slaves=["1"])
                    self.assertEqual("create_entry", result["type"])
                    self.assertEqual(30, result["data"]["local_update_interval"])
                    self.assertEqual([1], result["data"]["ecomain_selected_slaves"])
                    flow._update_entry_data.assert_called_once()

    async def test_ecoplug_options_save_and_cancel_from_actual_init(self):
        devices = [{"hardware_number": "TEST-PLUG-A", "name": "Plug A"},
                   {"hardware_number": "TEST-PLUG-B", "name": "Plug B"}]
        for cancel in (False, True):
            with self.subTest(cancel=cancel):
                entry = types.SimpleNamespace(data={"device_type": "ecoplug",
                    "username": "test@example.invalid", "password": "fake-password",
                    "ecoplug_devices": devices[:1]}, options={}, entry_id="offline-plug")
                flow = self.ConfigFlow.async_get_options_flow(entry)
                update = Mock()
                flow.hass = types.SimpleNamespace(config_entries=types.SimpleNamespace(async_update_entry=update))
                api = types.SimpleNamespace(generate_token=AsyncMock(return_value="fake-new-token"),
                                            get_hardware_list=AsyncMock(return_value=devices))
                with patch("custom_components.enecess.flows.ecoplug.EnecessApi", return_value=api), patch(
                    "custom_components.enecess.flows.options.async_remove_unconfigured_registry_entries"
                ) as cleanup:
                    result = await flow.async_step_init()
                    self.assertEqual("ecoplug_select", result["step_id"])
                    self.assertNotIn("modbus_polling", result["data_schema"].schema)
                    self.assertNotIn("local_update_interval", result["data_schema"].schema)
                    self.assertEqual(["TEST-PLUG-A"], result["data_schema"]({})["ecoplug_selected"])
                    api.generate_token.assert_awaited_once_with("test@example.invalid", "fake-password")
                    api.get_hardware_list.assert_awaited_once_with("fake-new-token", hardware_type=2)
                    result = await self.submit(flow, result, ecoplug_selected=["TEST-PLUG-B"],
                                               flow_action="cancel" if cancel else "save")
                    if cancel:
                        self.assertEqual("abort", result["type"])
                        self.assertEqual("user_cancelled", result["reason"])
                        cleanup.assert_not_called()
                        update.assert_not_called()
                        self.assertEqual(devices[:1], entry.data["ecoplug_devices"])
                    else:
                        self.assertEqual("create_entry", result["type"])
                        self.assertEqual({}, result["data"])
                        update.assert_called_once()
                        cleanup.assert_called_once()
                        persisted = update.call_args.kwargs["data"]
                        self.assertEqual(devices[1:], persisted["ecoplug_devices"])
                        self.assertEqual("fake-new-token", persisted["token"])
                        self.assertEqual(persisted, cleanup.call_args.kwargs["data"])

    async def test_ecoplug_options_retry_discovery_before_saving(self):
        current = [{"hardware_number": "TEST-PLUG-OLD", "name": "Old plug"}]
        new = [{"hardware_number": "TEST-PLUG-NEW", "name": "New plug"}]
        for failed_payload in (
            {"status": 500},
            {"status": 200, "data": []},
            {"status": 200, "data": [{}]},
        ):
            for cancel in (False, True):
                with self.subTest(failed_payload=failed_payload, cancel=cancel):
                    data = {
                        "device_type": "ecoplug",
                        "username": "test@example.invalid",
                        "password": "fake-password",
                        "token": "fake-old-token",
                        "ecoplug_devices": current,
                    }
                    entry = types.SimpleNamespace(data=data, options={}, entry_id="offline-plug")
                    flow = self.ConfigFlow.async_get_options_flow(entry)
                    update = Mock()
                    flow.hass = types.SimpleNamespace(
                        config_entries=types.SimpleNamespace(async_update_entry=update)
                    )
                    session = MagicMock()
                    login = MagicMock(status=200)
                    login.json = AsyncMock(return_value={
                        "status": 200, "data": {"token": "fake-new-token"}
                    })
                    session.post.return_value.__aenter__.return_value = login
                    hardware = MagicMock(status=200)
                    hardware.json = AsyncMock(side_effect=[
                        failed_payload,
                        {"status": 200, "data": [None, {}, *new]},
                    ])
                    session.get.return_value.__aenter__.return_value = hardware
                    with patch(
                        "custom_components.enecess.flows.ecoplug.async_get_clientsession", return_value=session
                    ), patch(
                        "custom_components.enecess.flows.options.async_remove_unconfigured_registry_entries"
                    ) as cleanup:
                        result = await flow.async_step_init()
                        self.assertEqual("ecoplug_select", result["step_id"])
                        self.assertEqual(
                            {"base": "no_devices_found" if failed_payload.get("data") == []
                             else "cannot_connect"},
                            result["errors"],
                        )
                        if cancel:
                            result = await self.submit(flow, result, flow_action="cancel")
                            self.assertEqual("user_cancelled", result["reason"])
                            hardware.json.assert_awaited_once()
                            update.assert_not_called()
                            cleanup.assert_not_called()
                            continue

                        self.assertEqual({"flow_action": "retry"}, result["data_schema"]({}))
                        result = await self.submit(flow, result, flow_action="retry")
                        self.assertEqual("ecoplug_select", result["step_id"])
                        self.assertEqual({}, result["errors"])
                        update.assert_not_called()
                        cleanup.assert_not_called()
                        self.assertEqual(current, entry.data["ecoplug_devices"])
                        hardware.json.assert_awaited()
                        self.assertEqual(2, hardware.json.await_count)
                        result = await self.submit(
                            flow, result, ecoplug_selected=["TEST-PLUG-NEW"],
                        )
                        self.assertEqual("create_entry", result["type"])
                        update.assert_called_once_with(
                            entry, data={**data, "token": "fake-new-token", "ecoplug_devices": new}
                        )
                        cleanup.assert_called_once()

    async def test_phase_read_failure_retry_save_and_cancel_journey(self):
        from test_ecomain_phase import Transport

        transport = Transport()
        transport.values[3009] = 139
        transport.fail_reads.add(2000)
        client = self.modbus.EnecessModbusClient("example.invalid", 502)
        client._client = transport
        flow = self.options_flow()
        flow._entry.runtime_data = types.SimpleNamespace(modbus_client=client)
        result = await flow.async_step_init()
        result = await self.submit(flow, result, extra_action="channel_configuration")
        result = await self.submit(flow, result, channel_device="0")
        self.assertEqual("settings_read_failed", result["errors"]["base"])
        commands = list(transport.commands)
        result = await self.submit(flow, result, flow_action="cancel")
        self.assertEqual("init", result["step_id"])
        self.assertEqual(commands, transport.commands)

        result = await self.submit(flow, result, extra_action="channel_configuration")
        result = await self.submit(flow, result, channel_device="0")
        self.assertEqual("settings_read_failed", result["errors"]["base"])
        transport.fail_reads.clear()
        result = await self.submit(flow, result)
        self.assertEqual("channel_configuration", result["step_id"])
        self.assertEqual({}, result["errors"])
        self.assertEqual("L1", result["data_schema"]({})["channel_10"]["phase"])
        self.assertFalse(any(command[0] == "write" for command in transport.commands))

        result = await self.submit(flow, result, channel_10={"phase": "L3"}, flow_action="save")
        self.assertEqual("init", result["step_id"])
        self.assertEqual(2, transport.values[2009])
        writes = [command for command in transport.commands if command[0] == "write"]
        self.assertEqual([("write", 2009, 2, 255)], writes)
        commands = list(transport.commands)
        result = await self.submit(flow, result, flow_action="cancel")
        self.assertEqual("abort", result["type"])
        self.assertEqual("user_cancelled", result["reason"])
        self.assertEqual(commands, transport.commands)
        self.assertEqual(2, transport.values[2009])
        self.remove_deselected.assert_not_called()
        flow._update_entry_data.assert_not_called()

    async def test_phase_switch_read_failure_retries_and_writes_only_selected_slave(self):
        from test_ecomain_phase import Transport

        transport = Transport()
        transport.values[3009] = 139
        transport.fail_reads.add(2010)
        client = self.modbus.EnecessModbusClient("example.invalid", 502)
        client._client = transport
        flow = self.options_flow()
        flow._entry.runtime_data = types.SimpleNamespace(modbus_client=client)
        result = await flow.async_step_init()
        result = await self.submit(flow, result, extra_action="channel_configuration")
        result = await self.submit(flow, result, channel_device="0")
        self.assertEqual({}, result["errors"])
        commands = list(transport.commands)
        result = await self.submit(flow, result, flow_action="back", channel_1={"phase": "L2"})
        self.assertEqual(commands, transport.commands)
        result = await self.submit(flow, result, channel_device="1")
        self.assertEqual("channel_configuration", result["step_id"])
        self.assertEqual("settings_read_failed", result["errors"]["base"])
        self.assertEqual(1, flow._channel_device)
        transport.fail_reads.clear()
        result = await self.submit(flow, result)
        self.assertEqual({}, result["errors"])
        self.assertEqual("L1", result["data_schema"]({})["channel_1"]["phase"])
        self.assertEqual(1, flow._channel_device)
        result = await self.submit(flow, result, channel_1={"phase": "L3"}, flow_action="save")
        self.assertEqual("init", result["step_id"])
        writes = [command for command in transport.commands if command[0] == "write"]
        self.assertEqual([("write", 2010, 2, 255)], writes)
        self.assertEqual(0, transport.values[2000])
        self.assertEqual(2, transport.values[2010])

    async def test_duplicate_labels_remove_only_selected_key(self):
        flow = self.options_flow()
        flow._extra_entities = [
            {"key": "a", "name": "Roof", "operation": "invert", "sources": ["main_l1_power_rt"]},
            {"key": "b", "name": "Roof", "operation": "invert", "sources": ["main_l2_power_rt"]},
        ]
        result = await flow.async_step_init()
        result = await self.submit(flow, result, extra_action="remove")
        for action in ("back", "cancel"):
            result = await self.submit(flow, result, extra_entity_remove="b", flow_action=action)
            self.assertEqual("init", result["step_id"])
            self.assertEqual(["a", "b"], [item["key"] for item in flow._extra_entities])
            result = await self.submit(flow, result, extra_action="remove")
            self.assertNotIn("extra_entity_remove", result["data_schema"]({}))
            result = await self.submit(flow, result)
            self.assertEqual({"extra_entity_remove": "invalid_input"}, result["errors"])
            self.assertEqual(["a", "b"], [item["key"] for item in flow._extra_entities])

        result = await self.submit(flow, result, extra_entity_remove="b")
        self.assertEqual("init", result["step_id"])
        self.assertEqual(["a"], [item["key"] for item in flow._extra_entities])
        flow._async_refresh_available_slaves.assert_awaited_once()
        self.remove_deselected.assert_not_called()
        flow._update_entry_data.assert_not_called()

    async def test_options_reject_removing_slave_used_by_each_extra_entity(self):
        for mode, expected_step in OPTIONS_STEPS.items():
            for operation in ("add_formula", "add_transform", "add_aggregate"):
                with self.subTest(mode=mode, operation=operation):
                    flow = self.options_flow(mode=mode)
                    source = "sub1_ch1_power_avg_1m" if mode == "cloud" else "sub1_ch1_power_rt"
                    source2 = "sub1_ch2_power_avg_1m" if mode == "cloud" else "sub1_ch2_power_rt"
                    result = await flow.async_step_init()
                    result = await self.submit(flow, result, extra_action=operation)
                    if operation == "add_formula":
                        result = await self.submit(flow, result, extra_entity_name="Sub formula", extra_formula_result_type="power")
                        result = await self.submit(flow, result, extra_formula_sources_power=[source])
                        result = await self.submit(flow, result, extra_formula_expression="a")
                    elif operation == "add_transform":
                        result = await self.submit(flow, result, extra_entity_name="Sub absolute",
                            extra_entity_operation="absolute", extra_entity_source=source)
                    else:
                        result = await self.submit(flow, result, extra_entity_source_kind="power")
                        result = await self.submit(flow, result, extra_entity_name="Sub sum",
                            extra_entity_operation="sum", extra_entity_sources=[source, source2])
                    result = await self.submit(flow, result, extra_action="finish", ecomain_selected_slaves=[])
                    self.assertEqual("form", result["type"])
                    self.assertEqual(result["step_id"], expected_step)
                    self.assertEqual("slave_in_use", result["errors"]["base"])
                    self.assertEqual([1], flow._options["ecomain_selected_slaves"])
                    self.remove_deselected.assert_not_called()
                    flow._update_entry_data.assert_not_called()
                    result = await self.submit(flow, result, extra_action="remove", ecomain_selected_slaves=["1"])
                    result = await self.submit(flow, result, extra_entity_remove=flow._extra_entities[0]["key"])
                    result = await self.submit(flow, result, extra_action="finish", ecomain_selected_slaves=[])
                    self.assertEqual("create_entry", result["type"])
                    self.assertEqual([], result["data"]["ecomain_selected_slaves"])

    async def test_unrelated_options_save_keeps_offline_selected_slaves(self):
        for available in (["1"], []):
            with self.subTest(available=available):
                flow = self.options_flow(selected=(1, 2))
                flow._available_slaves = available
                result = await flow.async_step_init()
                result = await self.submit(flow, result, extra_action="measurement_types")
                self.assertEqual("measurement_types_local", result["step_id"])
                result = await self.submit(flow, result, measurement_types=["power"])
                result = await self.submit(flow, result, extra_action="finish")
                self.assertEqual([1, 2], result["data"]["ecomain_selected_slaves"])

    async def test_offline_slave_can_be_explicitly_removed(self):
        flow = self.options_flow(selected=(1, 2))
        flow._available_slaves = ["1"]
        result = await flow.async_step_init()
        result = await self.submit(flow, result, extra_action="finish", ecomain_selected_slaves=["1"])
        self.assertEqual([1], result["data"]["ecomain_selected_slaves"])

    async def test_new_firmware_measurement_source_also_prevents_slave_removal(self):
        flow = self.options_flow()
        flow._entry.data["ecomain_firmware_version"] = 138
        result = await flow.async_step_init()
        result = await self.submit(flow, result, extra_action="measurement_types")
        self.assertEqual("measurement_types_local", result["step_id"])
        self.assertEqual(
            {"firmware_version": "139", "firmware_hint": ""}, result["description_placeholders"]
        )
        result = await self.submit(flow, result, measurement_types=["power", "voltage"])
        result = await self.submit(flow, result, extra_action="add_formula")
        result = await self.submit(flow, result, extra_entity_name="Sub voltage", extra_formula_result_type="voltage")
        result = await self.submit(flow, result, extra_formula_sources_voltage=["sub1_ch1_voltage_rt"])
        result = await self.submit(flow, result, extra_formula_expression="a")
        self.assertEqual("init", result["step_id"])
        result = await self.submit(flow, result, extra_action="finish", ecomain_selected_slaves=[])
        self.assertEqual("form", result["type"])
        self.assertEqual("slave_in_use", result["errors"]["base"])
        self.remove_deselected.assert_not_called()

    async def test_cloud_refresh_keeps_mapping_for_selected_missing_slave(self):
        flow = self.options_flow(selected=(1, 2), mode="cloud")
        flow._entry.data.update(username="test@example.invalid", password="fake-password",
            ecomain_cloud_slave_map={1: "TEST-OPTIONS-JOURNEY_1", 2: "TEST-OPTIONS-JOURNEY_2"})
        flow._cloud_slave_map = dict(flow._entry.data["ecomain_cloud_slave_map"])
        update = Mock()
        flow.hass = types.SimpleNamespace(config_entries=types.SimpleNamespace(async_update_entry=update))
        del flow._async_refresh_available_slaves
        del flow._update_entry_data
        api = types.SimpleNamespace(generate_token=AsyncMock(return_value="fake-new-token"),
            get_hardware_list=AsyncMock(side_effect=[
                [{"id": 17, "hardware_number": "TEST-OPTIONS-JOURNEY"}],
                [{"hardware_number": "TEST-OPTIONS-JOURNEY_1"}]]))
        with patch("custom_components.enecess.flows.ecomain.cloud.EnecessApi", return_value=api):
            result = await flow.async_step_init()
        self.assertEqual("ecomain_cloud_options", result["step_id"])
        self.assertEqual(["1"], flow._available_slaves)
        self.assertNotIn("modbus_polling", result["data_schema"].schema)
        self.assertNotIn("local_update_interval", result["data_schema"].schema)
        result = await self.submit(flow, result, extra_action="finish")
        self.assertEqual([1, 2], result["data"]["ecomain_selected_slaves"])
        self.assertEqual({1: "TEST-OPTIONS-JOURNEY_1", 2: "TEST-OPTIONS-JOURNEY_2"},
                         update.call_args.kwargs["data"]["ecomain_cloud_slave_map"])

    async def test_options_menu_by_add_method(self):
        for mode, expected_step in OPTIONS_STEPS.items():
            for action in ("back", "cancel"):
                with self.subTest(mode=mode, action=action):
                    flow = self.options_flow(mode=mode)
                    form = await flow.async_step_init()
                    self.assertEqual(form["step_id"], expected_step)
                    self.assertNotIn("mode", form["description_placeholders"])
                    child = await self.submit(flow, form, extra_action="measurement_types")
                    self.assertEqual(
                        child["step_id"],
                        "measurement_types" if mode == "cloud" else "measurement_types_local",
                    )
                    after_back = await self.submit(flow, child, flow_action=action)
                    self.assertEqual(after_back["step_id"], expected_step)
                    if mode == "cloud":
                        self.assertEqual(
                            list(map(str, after_back["data_schema"].schema)),
                            ["ecomain_selected_slaves", "extra_action"],
                        )
                    cancelled = await self.submit(flow, after_back, extra_action="cancel")
                    self.assertEqual(cancelled["type"], "abort")
                    self.assertEqual(cancelled["reason"], "user_cancelled")
                    flow._async_refresh_available_slaves.assert_awaited_once()
                    flow._update_entry_data.assert_not_called()

    async def test_aggregate_final_kind_is_locked_and_back_can_reselect(self):
        for options in (False, True):
            with self.subTest(options=options):
                if options:
                    flow = self.options_flow()
                    result = await flow.async_step_init()
                else:
                    flow = self.ConfigFlow()
                    flow._entry_data = {"device_type": "ecomain", "mode": "manual",
                        "ecomain_serial": "TEST-AGGREGATE", "ecomain_firmware_version": 139}
                    result = await flow.async_step_measurement_types()
                    result = await self.submit(flow, result, measurement_types=["power", "energy_forward"])
                result = await self.submit(flow, result, extra_action="add_aggregate")
                result = await self.submit(flow, result, extra_entity_source_kind="power")
                fields = {str(key): value for key, value in result["data_schema"].schema.items()}
                self.assertEqual(["power"], fields["extra_entity_source_kind"].config["options"])
                result = await self.submit(flow, result, flow_action="back")
                result = await self.submit(flow, result, extra_entity_source_kind="energy")
                fields = {str(key): value for key, value in result["data_schema"].schema.items()}
                self.assertEqual(["energy"], fields["extra_entity_source_kind"].config["options"])
                choices = fields["extra_entity_sources"].config["options"]
                sources = [choice["value"] for choice in choices[:2]]
                self.assertTrue(all("energy" in source for source in sources))
                result = await self.submit(flow, result, extra_entity_name="Energy sum",
                    extra_entity_operation="sum", extra_entity_sources=sources)
                self.assertEqual("init" if options else "extra_entities", result["step_id"])
                self.assertEqual("energy", flow._extra_entities[0]["source_kind"])
                self.assertEqual(sources, flow._extra_entities[0]["sources"])
