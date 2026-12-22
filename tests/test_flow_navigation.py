"""Exercise navigation through real flow handlers with offline HA boundaries."""

from copy import deepcopy
import types
import unittest
from unittest.mock import AsyncMock

import voluptuous as vol

from flow_test_support import select_formula_sources, load_flow, submit_values


class FlowNavigationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ConfigFlow = load_flow(self)
        from custom_components.enecess.flows.ecomain import local

        self.local_flow = local
        self.data = {"device_type": "ecomain", "mode": "manual", "ecomain_serial": "TEST-NAV-01",
                     "ecomain_firmware_version": 139}
        self.formula = {"extra_entity_name": "Difference", "extra_formula_result_type": "power",
                        "extra_entity_sources": ["main_l1_power_rt", "main_l2_power_rt"]}

    def flow(self, options=False):
        if options:
            return self.ConfigFlow.async_get_options_flow(types.SimpleNamespace(data=dict(self.data), options={}, entry_id="test"))
        flow = self.ConfigFlow()
        flow._entry_data = dict(self.data)
        flow.context = {}
        return flow

    def navigation_input(self, result, action, **values):
        return submit_values(result, {**values, "flow_action": action})

    async def menu(self, flow, options=False):
        return await flow._show_options_menu() if options else await flow.async_step_extra_entities()

    async def choose(self, flow, action, options=False):
        handler = flow.async_step_init if options else flow.async_step_extra_entities
        return await handler({"extra_action": action})

    async def test_menus_have_one_action_selector_with_navigation(self):
        for options in (False, True):
            with self.subTest(options=options):
                flow = self.flow(options)
                if not options:
                    await flow.async_step_measurement_types()
                result = await self.menu(flow, options)
                fields = {str(key): value for key, value in result["data_schema"].schema.items()}
                self.assertNotIn("flow_action", fields)
                actions = fields["extra_action"].config["options"]
                self.assertIn("finish", actions)
                self.assertIn("add_formula", actions)
                self.assertIn("cancel", actions)
                self.assertEqual(not options, "back" in actions)
                self.assertNotIn("continue", actions)

    async def test_menu_cancel_does_not_finish_or_save_options(self):
        for options in (False, True):
            with self.subTest(options=options):
                flow = self.flow(options)
                result = await self.menu(flow, options)
                handler = flow.async_step_init if options else flow.async_step_extra_entities
                result = await handler(result["data_schema"]({"extra_action": "cancel"}))
                self.assertEqual({"type": "abort", "reason": "user_cancelled"}, result)
                if options:
                    self.assertEqual({}, flow._entry.options)

    async def test_formula_selectors_offer_type_dropdown_then_grouped_source_dropdowns(self):
        for options in (False, True):
            flow = self.flow(options)
            result = await flow.async_step_extra_formula()
            fields = {str(key): value for key, value in result["data_schema"].schema.items()}
            self.assertEqual("dropdown", fields["extra_formula_result_type"].config["mode"])
            result = await flow.async_step_extra_formula(result["data_schema"]({
                "extra_entity_name": "Grouped sources", "extra_formula_result_type": "power"}))
            fields = {str(key): value for key, value in result["data_schema"].schema.items()}
            self.assertNotIn("extra_entity_sources", fields)
            source_fields = {key: value for key, value in fields.items()
                             if key.startswith("extra_formula_sources_")}
            self.assertIn("extra_formula_sources_power", source_fields)
            self.assertTrue(source_fields)
            for selector in source_fields.values():
                self.assertEqual("dropdown", selector.config["mode"])
                self.assertTrue(selector.config["multiple"])

    async def test_dropdown_required_only_with_declared_selection(self):
        for options in (False, True):
            with self.subTest(options=options):
                flow = self.flow(options)
                await self.menu(flow, options)
                result = await self.choose(flow, "add_formula", options)
                fields = result["data_schema"].schema
                result_type = next(key for key in fields if str(key) == "extra_formula_result_type")
                self.assertIsInstance(result_type, vol.Required)
                self.assertIn(result_type.default(), fields[result_type].config["options"])
                invalid = flow._navigation_fields(
                    flow._navigation_forms["extra_formula"]["data_schema"],
                    {"extra_formula_result_type": "missing"},
                    step="extra_formula",
                )
                self.assertNotIn("extra_formula_result_type", vol.Schema(invalid)({}))

                await select_formula_sources(flow, self.formula)
                await flow.async_step_extra_formula_expression({"extra_formula_expression": "a-b"})
                original = deepcopy(flow._extra_entities)
                choice = {"extra_formula_entity": original[0]["key"]}
                result = await self.choose(flow, "edit_formula", options)
                step = result["step_id"]
                self.assertEqual("extra_formula_edit", step)
                self.assertNotIn("extra_formula_entity", result["data_schema"]({}))
                schema = flow._navigation_forms[step]["data_schema"]
                replay = flow._navigation_fields(schema, choice, step=step)
                edit = next(key for key in replay if str(key) == "extra_formula_entity")
                self.assertIsInstance(edit, vol.Optional)
                self.assertEqual(choice, vol.Schema(replay)({}))

                result = await flow.async_step_extra_formula_edit(
                    self.navigation_input(result, "back", **choice)
                )
                self.assertEqual("init" if options else "extra_entities", result["step_id"])
                self.assertEqual(original, flow._extra_entities)
                result = await self.choose(flow, "edit_formula", options)
                self.assertEqual(original[0]["key"], result["data_schema"]({})["extra_formula_entity"])
                result = await flow.async_step_extra_formula_edit(self.navigation_input(result, "cancel"))
                self.assertEqual("init" if options else "extra_entities", result["step_id"])
                self.assertEqual(original, flow._extra_entities)

    async def test_back_from_expression_keeps_sources_but_resubmit_clears_expression(self):
        for options in (False, True):
            with self.subTest(options=options):
                flow = self.flow(options)
                await self.menu(flow, options)
                await self.choose(flow, "add_formula", options)
                result = await select_formula_sources(flow, self.formula)
                result = await flow.async_step_extra_formula_expression(self.navigation_input(
                    result, "back", extra_formula_expression="a +"))
                self.assertEqual("extra_formula_sources", result["step_id"])
                values = result["data_schema"]({})
                self.assertEqual("Difference", flow._formula_draft["name"])
                self.assertEqual(self.formula["extra_entity_sources"], values["extra_formula_sources_power"])
                result = await flow.async_step_extra_formula_sources(values)
                self.assertEqual("", result["data_schema"]({})["extra_formula_expression"])
                result = await flow.async_step_extra_formula_expression(result["data_schema"]({}))
                self.assertEqual("formula_invalid", result["errors"]["base"])
                self.assertEqual([], flow._extra_entities)
                result = await flow.async_step_extra_formula_expression(self.navigation_input(result, "cancel"))
                self.assertEqual("init" if options else "extra_entities", result["step_id"])
                result = await self.choose(flow, "add_formula", options)
                self.assertEqual("", result["data_schema"]({})["extra_entity_name"])

    async def test_cancel_edit_preserves_original_and_other_saved_entities(self):
        for options in (False, True):
            flow = self.flow(options)
            await self.menu(flow, options)
            for name, expression in (("Difference", "a-b"), ("Total", "a+b")):
                await self.choose(flow, "add_formula", options)
                await select_formula_sources(flow, {**self.formula, "extra_entity_name": name})
                await flow.async_step_extra_formula_expression({"extra_formula_expression": expression})
            self.assertEqual(len(flow._extra_entities), 2)
            original = deepcopy(flow._extra_entities)
            await self.choose(flow, "edit_formula", options)
            await flow.async_step_extra_formula_edit({"extra_formula_entity": original[0]["key"]})
            result = await select_formula_sources(flow, {**self.formula, "extra_entity_name": "Changed"})
            self.assertEqual("", result["data_schema"]({})["extra_formula_expression"])
            self.assertEqual({"a": "main_l1_power_rt", "b": "main_l2_power_rt"},
                             flow._formula_draft["variables"])
            result = await flow.async_step_extra_formula_expression(self.navigation_input(
                result, "back", extra_formula_expression="a * b"))
            self.assertEqual(result["step_id"], "extra_formula_sources")
            self.assertEqual(flow._extra_entities, original)
            result = await flow.async_step_extra_formula_sources(submit_values(
                result, {"extra_formula_sources_power": ["main_l2_power_rt", "main_l1_power_rt"]}))
            self.assertEqual(result["step_id"], "extra_formula_expression")
            self.assertEqual(flow._formula_draft["variables"], {"a": "main_l2_power_rt", "b": "main_l1_power_rt"})
            self.assertEqual(result["data_schema"]({})["extra_formula_expression"], "")
            result = await flow.async_step_extra_formula_expression(self.navigation_input(result, "cancel"))
            self.assertEqual(flow._extra_entities, original)
            self.assertEqual(result["step_id"], "init" if options else "extra_entities")

    async def test_back_from_menu_keeps_saved_extras_and_protects_their_sources(self):
        flow = self.flow()
        await flow.async_step_measurement_types()
        await flow.async_step_measurement_types({"measurement_types": ["power", "energy_forward"]})
        await self.choose(flow, "add_formula")
        await select_formula_sources(flow, self.formula)
        result = await flow.async_step_extra_formula_expression({"extra_formula_expression": "a-b"})
        original = deepcopy(flow._extra_entities)
        result = await flow.async_step_extra_entities(self.navigation_input(result, "back"))
        self.assertEqual("measurement_types_local", result["step_id"])
        self.assertEqual(original, flow._extra_entities)
        result = await flow.async_step_measurement_types({"measurement_types": ["energy_forward"]})
        self.assertEqual("measurement_in_use", result["errors"]["base"])
        result = await flow.async_step_measurement_types({"measurement_types": ["power", "energy_forward"]})
        self.assertEqual("extra_entities", result["step_id"])
        self.assertEqual(original, flow._extra_entities)

    async def test_back_then_reorder_sources_rebinds_variables_and_clears_expression(self):
        for options in (False, True):
            flow = self.flow(options)
            await self.menu(flow, options)
            await self.choose(flow, "add_formula", options)
            result = await select_formula_sources(flow, self.formula)
            original = result["description_placeholders"]["variables"]
            await flow.async_step_extra_formula_expression(self.navigation_input(result, "back", extra_formula_expression="a-b"))
            result = await flow.async_step_extra_formula_sources({
                "extra_formula_sources_power": list(reversed(self.formula["extra_entity_sources"]))})
            self.assertNotEqual(original, result["description_placeholders"]["variables"])
            self.assertEqual({"a": "main_l2_power_rt", "b": "main_l1_power_rt"},
                             flow._formula_draft["variables"])
            self.assertEqual("", result["data_schema"]({})["extra_formula_expression"])

    async def test_empty_extra_choices_keep_errors_and_no_default(self):
        for options in (False, True):
            with self.subTest(options=options):
                flow = self.flow(options)
                if options:
                    flow._options["measurement_types"] = ["energy_forward"]
                else:
                    flow._measurement_types = ["energy_forward"]
                result = await flow.async_step_extra_transform()
                self.assertEqual({"base": "no_source_entities"}, result["errors"])
                self.assertNotIn("extra_entity_source", result["data_schema"]({}))
                result = await flow.async_step_extra_remove()
                self.assertEqual({"base": "no_extra_entities"}, result["errors"])
                self.assertNotIn("extra_entity_remove", result["data_schema"]({}))

    async def test_setup_requires_a_new_removal_choice_after_back_or_cancel(self):
        for action in ("back", "cancel"):
            with self.subTest(action=action):
                flow = self.flow()
                flow._extra_entities = [
                    {"key": "a", "name": "Roof", "operation": "invert", "sources": ["main_l1_power_rt"]},
                    {"key": "b", "name": "Roof", "operation": "invert", "sources": ["main_l2_power_rt"]},
                ]
                await self.menu(flow)
                result = await self.choose(flow, "remove")
                result = await flow.async_step_extra_remove(
                    self.navigation_input(result, action, extra_entity_remove="b")
                )
                self.assertEqual("extra_entities", result["step_id"])
                result = await self.choose(flow, "remove")
                values = result["data_schema"]({})
                self.assertNotIn("extra_entity_remove", values)
                result = await flow.async_step_extra_remove(values)
                self.assertEqual({"extra_entity_remove": "invalid_input"}, result["errors"])
                self.assertEqual(["a", "b"], [item["key"] for item in flow._extra_entities])

    async def test_empty_extra_forms_allow_back_and_cancel_without_saving(self):
        for options in (False, True):
            for action, step in (("add_transform", "extra_transform"), ("add_aggregate", "extra_aggregate_kind"),
                                 ("add_formula", "extra_formula"), ("edit_formula", "extra_formula_edit"),
                                 ("remove", "extra_remove")):
                for navigation in ("back", "cancel"):
                    with self.subTest(options=options, step=step, navigation=navigation):
                        flow = self.flow(options)
                        await self.menu(flow, options)
                        if action in ("edit_formula", "remove"):
                            await self.choose(flow, "add_formula", options)
                            await select_formula_sources(flow, self.formula)
                            await flow.async_step_extra_formula_expression({"extra_formula_expression": "a-b"})
                        original = deepcopy(flow._extra_entities)
                        result = await self.choose(flow, action, options)
                        self.assertEqual(step, result["step_id"])
                        result = await getattr(flow, "async_step_" + step)(self.navigation_input(result, navigation))
                        self.assertEqual("init" if options else "extra_entities", result["step_id"])
                        self.assertEqual(original, flow._extra_entities)

    async def test_aggregate_back_preserves_draft_and_cancel_does_not_add(self):
        for options in (False, True):
            flow = self.flow(options)
            await self.menu(flow, options)
            await self.choose(flow, "add_aggregate", options)
            result = await flow.async_step_extra_aggregate_kind({"extra_entity_source_kind": "power"})
            values = self.navigation_input(result, "back", extra_entity_name="Sum",
                                           extra_entity_operation="sum", extra_entity_sources=self.formula["extra_entity_sources"])
            result = await flow.async_step_extra_aggregate(values)
            self.assertEqual("extra_aggregate_kind", result["step_id"])
            result = await flow.async_step_extra_aggregate_kind(result["data_schema"]({}))
            self.assertEqual("Sum", result["data_schema"]({})["extra_entity_name"])
            result = await flow.async_step_extra_aggregate(self.navigation_input(result, "cancel"))
            self.assertEqual("init" if options else "extra_entities", result["step_id"])
            self.assertEqual([], flow._extra_entities)

    async def test_measurement_cancel_keeps_saved_selection(self):
        flow = self.flow(True)
        original = deepcopy(flow._options)
        await self.menu(flow, True)
        result = await self.choose(flow, "measurement_types", True)
        result = await flow.async_step_measurement_types(self.navigation_input(result, "cancel", measurement_types=[]))
        self.assertEqual("init", result["step_id"])
        self.assertEqual(original, flow._options)

    async def test_manual_back_restores_inputs_and_cancel_aborts(self):
        flow = self.flow()
        await flow.async_step_user()
        await flow.async_step_user({"device_type": "ecomain"})
        await flow.async_step_ecomain_mode({"mode": "manual"})
        result = await flow.async_step_ecomain_manual({"ecomain_host": "example.invalid", "ecomain_serial": "TEST-NEW-01"})
        result = await flow.async_step_ecomain_local_confirm(self.navigation_input(result, "back"))
        self.assertEqual("ecomain_manual", result["step_id"])
        self.assertEqual("example.invalid", result["data_schema"]({})["ecomain_host"])
        result = await flow.async_step_ecomain_manual(self.navigation_input(result, "cancel"))
        self.assertEqual({"type": "abort", "reason": "user_cancelled"}, result)

    async def test_discovered_entry_confirmation_has_no_navigation_actions(self):
        flow = self.ConfigFlow()
        flow.context = {"source": "zeroconf"}
        discovery = self.local_flow.DEVICE_CONFIGS["ecomain"].discovery
        result = await flow.async_step_zeroconf(types.SimpleNamespace(
            type=discovery.mdns_type,
            name=f"{discovery.mdns_prefix}TEST-DISCOVERED-01.{discovery.mdns_type}",
            hostname="test-device.local.", host="192.0.2.10"))
        self.assertEqual("ecomain_local_confirm", result["step_id"])
        self.assertEqual({}, result["data_schema"].schema)
        self.assertFalse(flow.context.get("confirm_only", False))

        flow._ecomain_local_config.update(ecomain_online_slaves=[], ecomain_firmware_version=139)
        result = await flow.async_step_ecomain_local_confirm(result["data_schema"]({}))
        self.assertEqual("ecomain_local_setup", result["step_id"])
        self.assertFalse(flow.context.get("confirm_only", False))
        actions = next(value.config["options"] for key, value in result["data_schema"].schema.items()
                       if str(key) == "flow_action")
        self.assertIn("back", actions)
        result = await flow.async_step_ecomain_local_setup(self.navigation_input(result, "back"))
        self.assertEqual("ecomain_local_confirm", result["step_id"])
        self.assertEqual({}, result["data_schema"].schema)
        self.assertFalse(flow.context.get("confirm_only", False))

    async def test_user_started_local_confirmation_keeps_back_action(self):
        for mode in ("manual", "auto"):
            with self.subTest(mode=mode):
                flow = self.flow()
                flow._async_mdns_scan = AsyncMock(return_value=[self.local_flow.DiscoveredDevice(
                    serial="TEST-SCAN-01", hostname="test-device.local", service_name="test-service", ip="192.0.2.10")])
                await flow.async_step_user()
                await flow.async_step_user({"device_type": "ecomain"})
                await flow.async_step_ecomain_mode({"mode": mode})
                if mode == "manual":
                    result = await flow.async_step_ecomain_manual({"ecomain_host": "192.0.2.10", "ecomain_serial": "TEST-SCAN-01"})
                else:
                    result = await flow.async_step_ecomain_auto_scan({"ecomain_serial": "TEST-SCAN-01"})
                self.assertEqual("ecomain_local_confirm", result["step_id"])
                actions = next(value.config["options"] for key, value in result["data_schema"].schema.items()
                               if str(key) == "flow_action")
                self.assertIn("back", actions)
                result = await flow.async_step_ecomain_local_confirm(self.navigation_input(result, "back"))
                self.assertEqual("ecomain_manual" if mode == "manual" else "ecomain_auto_scan", result["step_id"])

    async def test_all_initial_intermediate_forms_offer_navigation(self):
        steps = ("ecomain_mode", "ecomain_auto_scan", "ecomain_manual", "ecomain_local_confirm",
                 "ecomain_local_setup", "ecomain_cloud_login", "ecoplug_cloud_login", "ecoplug_select",
                 "ecomain_cloud_master", "ecomain_cloud_confirm", "measurement_types_local")
        for step in steps:
            with self.subTest(step=step):
                flow = self.flow()
                flow._async_mdns_scan = AsyncMock(return_value=[])
                flow._ecomain_local_config = {"ecomain_serial": "TEST-NAV-01", "ecomain_host": "example.invalid",
                                               "ecomain_online_slaves": ["1"], "ecomain_firmware_version": 139}
                flow._cloud_token = "fake-token"
                flow._cloud_username = "test@example.invalid"
                flow._cloud_password = "fake-password"
                flow._cloud_api = types.SimpleNamespace()
                flow._ecomain_cloud_config = {"ecomain_cloud_slaves": [], "ecomain_masters": []}
                result = await getattr(flow, "async_step_" + step)()
                if step == "ecomain_cloud_master":
                    self.assertNotIn("ecomain_cloud_master_id", result["data_schema"]({}))
                result = await getattr(flow, "async_step_" + step)(self.navigation_input(result, "cancel"))
                self.assertEqual({"type": "abort", "reason": "user_cancelled"}, result)
                self.assertEqual({}, flow._entry_data)
                self.assertIsNone(flow._cloud_token)

    async def test_navigation_forms_are_not_marked_confirmation_only(self):
        flow = self.flow()
        await flow.async_step_ecomain_local_confirm()
        self.assertFalse(flow.context.get("confirm_only", False))

    async def test_options_root_cancel_exits_without_saving(self):
        flow = self.flow(True)
        result = await self.menu(flow, True)
        result = await flow.async_step_init(self.navigation_input(result, "cancel"))
        self.assertEqual("abort", result["type"])
        self.assertEqual("user_cancelled", result["reason"])
        self.assertEqual({}, flow._entry.options)

    async def test_empty_login_forms_allow_back_without_authentication(self):
        for device, step, previous in (("ecomain", "ecomain_cloud_login", "ecomain_mode"),
                                       ("ecoplug", "ecoplug_cloud_login", "user")):
            flow = self.flow()
            await flow.async_step_user()
            result = await flow.async_step_user({"device_type": device})
            if device == "ecomain":
                result = await flow.async_step_ecomain_mode({"mode": "cloud"})
            result = await getattr(flow, "async_step_" + step)(self.navigation_input(result, "back"))
            self.assertEqual(previous, result["step_id"])
            self.assertIsNone(flow._cloud_token)

    async def test_continue_still_requires_manual_fields(self):
        flow = self.flow()
        result = await flow.async_step_ecomain_manual()
        result = await flow.async_step_ecomain_manual(self.navigation_input(result, "continue"))
        self.assertEqual("ecomain_manual", result["step_id"])
        self.assertTrue(result["errors"])

    async def test_phase_navigation_never_reads_or_writes_and_preserves_draft(self):
        from test_ecomain_phase import Transport
        transport = Transport()
        transport.values[3009] = 139
        client = self.local_flow.EnecessModbusClient("example.invalid", 502)
        client._client = transport
        flow = self.flow(True)
        flow._entry.runtime_data = types.SimpleNamespace(modbus_client=client)
        await self.menu(flow, True)
        await self.choose(flow, "channel_configuration", True)
        result = await flow.async_step_channel_device({"channel_device": "0"})
        previous_commands = list(transport.commands)
        result = await flow.async_step_channel_configuration(self.navigation_input(result, "back", channel_1={"phase": "L2"}))
        self.assertEqual("channel_device", result["step_id"])
        self.assertEqual(previous_commands, transport.commands)
        result = await flow.async_step_channel_device(result["data_schema"]({}))
        self.assertEqual("L2", result["data_schema"]({})["channel_1"]["phase"])
        previous_commands = list(transport.commands)
        result = await flow.async_step_channel_configuration(self.navigation_input(result, "cancel"))
        self.assertEqual("init", result["step_id"])
        self.assertEqual(previous_commands, transport.commands)
        self.assertFalse(any(command[0] == "write" for command in transport.commands))

    async def test_changing_channel_device_does_not_reuse_another_devices_draft(self):
        from test_ecomain_phase import Transport
        transport = Transport()
        transport.values[3009] = 139
        client = self.local_flow.EnecessModbusClient("example.invalid", 502)
        client._client = transport
        flow = self.flow(True)
        flow._options["ecomain_selected_slaves"] = [1]
        flow._available_slaves = ["1"]
        flow._entry.runtime_data = types.SimpleNamespace(modbus_client=client)
        await flow.async_step_channel_device()
        result = await flow.async_step_channel_device({"channel_device": "0"})
        await flow.async_step_channel_configuration(self.navigation_input(result, "back", channel_1={"phase": "L2"}))
        result = await flow.async_step_channel_device({"channel_device": "1"})
        self.assertEqual("L1", result["data_schema"]({})["channel_1"]["phase"])
        self.assertFalse(any(command[0] == "write" for command in transport.commands))

    async def test_changing_channel_device_while_going_back_discards_old_phase_draft(self):
        from test_ecomain_phase import Transport
        transport = Transport()
        transport.values[3009] = 139
        client = self.local_flow.EnecessModbusClient("example.invalid", 502)
        client._client = transport
        flow = self.flow(True)
        flow._options["ecomain_selected_slaves"] = [1]
        flow._available_slaves = ["1"]
        flow._entry.runtime_data = types.SimpleNamespace(modbus_client=client)
        await self.menu(flow, True)
        await self.choose(flow, "channel_configuration", True)
        result = await flow.async_step_channel_device({"channel_device": "0"})
        result = await flow.async_step_channel_configuration(self.navigation_input(result, "back", channel_1={"phase": "L2"}))
        await flow.async_step_channel_device(self.navigation_input(result, "back", channel_device="1"))
        result = await self.choose(flow, "channel_configuration", True)
        self.assertEqual("1", result["data_schema"]({})["channel_device"])
        result = await flow.async_step_channel_device(result["data_schema"]({}))
        self.assertEqual("L1", result["data_schema"]({})["channel_1"]["phase"])
        self.assertFalse(any(command[0] == "write" for command in transport.commands))

    async def test_back_to_slave_selection_cannot_remove_formula_sources(self):
        for cloud in (False, True):
            with self.subTest(cloud=cloud):
                flow = self.flow()
                flow._mode = "cloud" if cloud else "manual"
                flow._ecomain_local_config = {"ecomain_serial": "TEST-NAV-01", "ecomain_host": "example.invalid",
                                               "ecomain_online_slaves": ["1"], "ecomain_firmware_version": 139}
                flow._cloud_username = "test@example.invalid"
                flow._cloud_password = "fake-password"
                flow._cloud_token = "fake-token"
                flow._ecomain_cloud_config = {"ecomain_cloud_master": {"hardware_number": "TEST-NAV-01"},
                    "ecomain_cloud_slaves": [{"hardware_number": "TEST-NAV-01_1", "index": 1}]}
                step = "ecomain_cloud_confirm" if cloud else "ecomain_local_setup"
                select_slaves = getattr(flow, "async_step_" + step)
                await select_slaves()
                await select_slaves({"ecomain_selected_slaves": ["1"]})
                await flow.async_step_measurement_types({"measurement_types": ["power"]})
                await self.choose(flow, "add_formula")
                source = "sub1_ch1_power_avg_1m" if cloud else "sub1_ch1_power_rt"
                await select_formula_sources(flow, {**self.formula, "extra_entity_sources": [source]})
                result = await flow.async_step_extra_formula_expression({"extra_formula_expression": "a"})
                original = deepcopy(flow._extra_entities)
                result = await flow.async_step_extra_entities(self.navigation_input(result, "back"))
                result = await flow.async_step_measurement_types(self.navigation_input(result, "back"))
                self.assertEqual(step, result["step_id"])
                result = await select_slaves({"ecomain_selected_slaves": []})
                self.assertEqual(step, result["step_id"])
                self.assertEqual("slave_in_use", result["errors"]["base"])
                self.assertEqual(original, flow._extra_entities)
