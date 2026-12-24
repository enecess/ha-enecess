"""Exercise complete setup journeys through submitted forms with offline services."""

import types
import unittest
from unittest.mock import AsyncMock, MagicMock

import voluptuous as vol

from flow_test_support import load_flow, submit_values


class SetupJourneyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ConfigFlow = load_flow(self)
        from custom_components.enecess.clients import cloud
        from custom_components.enecess.flows.ecomain import local

        self.cloud_client = cloud
        self.local_flow = local

    def flow(self):
        f = self.ConfigFlow()
        f.context = {}
        f.async_set_unique_id = AsyncMock(return_value=None)
        return f

    async def submit(self, f, r, **values):
        values = submit_values(r, values)
        return await getattr(f, 'async_step_' + r['step_id'])(values)

    async def local(self, mode, slaves):
        f = self.flow()
        f._async_mdns_scan = AsyncMock(return_value=[self.local_flow.DiscoveredDevice('TEST-AUDIT-01', 'audit.local', 'audit', '192.0.2.10')])
        async def validate(host, port):
            f._ecomain_local_config.update(ecomain_online_slaves=list(slaves), ecomain_firmware_version=139)
        f._async_validate_local_device = AsyncMock(side_effect=validate)
        if mode == 'zeroconf':
            discovery = self.local_flow.DEVICE_CONFIGS['ecomain'].discovery
            r = await f.async_step_zeroconf(types.SimpleNamespace(type=discovery.mdns_type, name=f'{discovery.mdns_prefix}TEST-AUDIT-01.{discovery.mdns_type}', hostname='audit.local.', host='192.0.2.10'))
        else:
            r = await f.async_step_user()
            r = await self.submit(f, r, device_type='ecomain')
            r = await self.submit(f, r, mode=mode)
            if mode == 'manual':
                r = await self.submit(f, r, ecomain_serial='TEST-AUDIT-01', ecomain_host='192.0.2.10')
            else:
                r = await self.submit(f, r, ecomain_serial='TEST-AUDIT-01')
        r = await self.submit(f, r)
        self.assertEqual('ecomain_local_setup', r['step_id'])
        defaults = r['data_schema']({})
        self.assertEqual('5', defaults.get('local_update_interval'))
        if slaves:
            self.assertEqual(list(slaves), defaults['ecomain_selected_slaves'])
        else:
            self.assertNotIn('ecomain_selected_slaves', defaults)
        fields = r['data_schema'].schema
        self.assertNotIn('modbus_polling', fields)
        self.assertEqual(['local_update_interval', 'flow_action'], list(map(str, fields))[-2:])
        interval = next(key for key in fields if str(key) == 'local_update_interval')
        self.assertIsInstance(interval, vol.Required)
        select = fields[interval].config
        self.assertEqual('dropdown', select['mode'])
        self.assertEqual('local_update_interval', select['translation_key'])
        self.assertEqual(['1', '5', '10', '30', '60'], select['options'])
        r = await self.submit(f, r, local_update_interval='30')
        self.assertEqual('measurement_types_local', r['step_id'])
        r = await self.submit(f, r, measurement_types=['power'])
        return f, r

    async def cloud(self, device='ecomain', fail=None, records=None):
        f = self.flow()
        if records is None:
            records = [{'id': 1, 'hardware_number': 'TEST-CLOUD-01'}, {'id': 2, 'hardware_number': 'TEST-CLOUD-02'}]
        async def hardware(token, hardware_type, parent_id=None):
            if hardware_type in (0, 2):
                return records
            if fail:
                raise fail
            return [{'hardware_number': f'TEST-CLOUD-0{parent_id}_1'}]
        f._cloud_api = types.SimpleNamespace(generate_token=AsyncMock(return_value='fake-token'), get_hardware_list=AsyncMock(side_effect=hardware))
        r = await f.async_step_user()
        r = await self.submit(f, r, device_type=device)
        if device == 'ecomain':
            r = await self.submit(f, r, mode='cloud')
        r = await self.submit(f, r, username='user@example.invalid', password='fake-password')
        return f, r

    async def test_success_local_all_entry_paths(self):
        for mode in ('manual', 'auto', 'zeroconf'):
            for slaves in ([], ['1']):
                with self.subTest(mode=mode, slaves=slaves):
                    f, r = await self.local(mode, slaves)
                    r = await self.submit(f, r, extra_action='finish')
                    self.assertEqual('create_entry', r['type'])
                    self.assertEqual([1] if slaves else [], r['data']['ecomain_selected_slaves'])
                    self.assertEqual(['power'], r['options']['measurement_types'])
                    self.assertIs(type(r['options']['local_update_interval']), int)
                    self.assertEqual(30, r['options']['local_update_interval'])
                    self.assertNotIn('modbus_polling', r['options'])
                    f._async_validate_local_device.assert_awaited_once()

    async def test_success_cloud_and_master_change(self):
        f, r = await self.cloud()
        r = await self.submit(f, r, ecomain_cloud_master_id='1')
        r = await self.submit(f, r, ecomain_selected_slaves=['1'])
        self.assertEqual('measurement_types', r['step_id'])
        r = await self.submit(f, r, measurement_types=['power'])
        for unused in range(3):
            r = await self.submit(f, r, flow_action='back')
        self.assertEqual('ecomain_cloud_master', r['step_id'])
        r = await self.submit(f, r, ecomain_cloud_master_id='2')
        r = await self.submit(f, r, ecomain_selected_slaves=['1'])
        r = await self.submit(f, r, measurement_types=['power'])
        r = await self.submit(f, r, extra_action='finish')
        self.assertEqual('TEST-CLOUD-02', r['data']['ecomain_serial'])
        self.assertEqual({1: 'TEST-CLOUD-02_1'}, r['data']['ecomain_cloud_slave_map'])

    async def test_cloud_hardware_discovery_preserves_good_choices_and_can_retry(self):
        flow = self.flow()
        session = MagicMock()
        login = MagicMock(status=200)
        login.json = AsyncMock(return_value={"status": 200, "data": {"token": "fake-token"}})
        session.post.return_value.__aenter__.return_value = login
        hardware = MagicMock(status=200)
        hardware.json = AsyncMock(side_effect=[
            {"status": 200, "data": [{"id": 16}]},
            {"status": 200, "data": [
                None,
                {"id": None, "hardware_number": "TEST-NIL"},
                {"id": "17", "hardware_number": "TEST-VALID-MAIN"},
            ]},
            {"status": 200, "data": [{"hardware_number": "TEST-BAD-SUFFIX"}]},
            {"status": 200, "data": [
                {"hardware_number": "TEST-BAD-SUFFIX"},
                {"hardware_number": "TEST-VALID-MAIN_2"},
            ]},
        ])
        session.get.return_value.__aenter__.return_value = hardware
        flow._cloud_api = self.cloud_client.EnecessApi(session, "https://example.invalid")

        result = await flow.async_step_user()
        result = await self.submit(flow, result, device_type="ecomain")
        result = await self.submit(flow, result, mode="cloud")
        credentials = {"username": "user@example.invalid", "password": "fake-password"}
        result = await self.submit(flow, result, **credentials)
        self.assertEqual("ecomain_cloud_login", result["step_id"])
        self.assertEqual({"base": "cannot_connect"}, result["errors"])
        result = await self.submit(flow, result, **credentials)
        self.assertEqual("17", result["data_schema"]({})["ecomain_cloud_master_id"])
        result = await self.submit(flow, result, ecomain_cloud_master_id="17")
        self.assertEqual("ecomain_cloud_master", result["step_id"])
        self.assertEqual({"base": "cannot_connect"}, result["errors"])
        result = await self.submit(flow, result, ecomain_cloud_master_id="17")
        self.assertEqual(["2"], result["data_schema"]({})["ecomain_selected_slaves"])
        self.assertEqual("17", session.get.call_args.kwargs["params"]["parent_id"])
        result = await self.submit(flow, result, ecomain_selected_slaves=["2"])
        result = await self.submit(flow, result, measurement_types=["power"])
        result = await self.submit(flow, result, extra_action="finish")
        self.assertEqual("create_entry", result["type"])
        self.assertEqual("TEST-VALID-MAIN", result["data"]["ecomain_serial"])
        self.assertEqual({2: "TEST-VALID-MAIN_2"}, result["data"]["ecomain_cloud_slave_map"])

    async def test_cloud_credentials_change_refreshes_devices_and_saved_credentials(self):
        f, r = await self.cloud()
        r = await self.submit(f, r, ecomain_cloud_master_id='1')
        r = await self.submit(f, r, ecomain_selected_slaves=['1'])
        r = await self.submit(f, r, measurement_types=['power'])
        for unused in range(4):
            r = await self.submit(f, r, flow_action='back')
        self.assertEqual('ecomain_cloud_login', r['step_id'])
        f._cloud_api.generate_token.return_value = 'replacement-token'
        f._cloud_api.get_hardware_list.side_effect = None
        f._cloud_api.get_hardware_list.return_value = [{'id': 3, 'hardware_number': 'TEST-CLOUD-03'}]
        r = await self.submit(f, r, username='replacement@example.invalid', password='replacement-password')
        self.assertIsNone(f._measurement_types)
        self.assertEqual('3', r['data_schema']({})['ecomain_cloud_master_id'])
        f._cloud_api.get_hardware_list.return_value = []
        r = await self.submit(f, r, ecomain_cloud_master_id='3')
        r = await self.submit(f, r)
        r = await self.submit(f, r, measurement_types=['power'])
        r = await self.submit(f, r, extra_action='finish')
        self.assertEqual('create_entry', r['type'])
        self.assertEqual('replacement@example.invalid', r['data']['username'])
        self.assertEqual('replacement-password', r['data']['password'])
        self.assertEqual('TEST-CLOUD-03', r['data']['ecomain_serial'])

    async def test_local_back_visits_actual_pages_without_repeating_network_work(self):
        for mode in ('manual', 'auto', 'zeroconf'):
            for slaves in ([], ['1']):
                with self.subTest(mode=mode, slaves=slaves):
                    f, r = await self.local(mode, slaves)
                    previous_pages = ['measurement_types_local', 'ecomain_local_setup', 'ecomain_local_confirm']
                    if mode != 'zeroconf':
                        previous_pages.extend(['ecomain_manual' if mode == 'manual' else 'ecomain_auto_scan', 'ecomain_mode', 'user'])
                    for expected in previous_pages:
                        r = await self.submit(f, r, flow_action='back')
                        self.assertEqual(expected, r['step_id'])
                        if expected == 'ecomain_local_setup':
                            self.assertEqual('30', r['data_schema']({})['local_update_interval'])
                    f._async_validate_local_device.assert_awaited_once()
                    self.assertEqual(1 if mode == 'auto' else 0, f._async_mdns_scan.await_count)

    async def test_ecoplug_credentials_change_then_finish(self):
        f, r = await self.cloud('ecoplug')
        r = await self.submit(f, r, flow_action='back', ecoplug_selected=['TEST-CLOUD-01'])
        r = await self.submit(f, r, username='other@example.invalid', password='other-password')
        self.assertNotIn('ecoplug_selected', r['data_schema']({}))
        r = await self.submit(f, r, ecoplug_selected=['TEST-CLOUD-02'])
        self.assertEqual('create_entry', r['type'])
        self.assertEqual('other@example.invalid', r['data']['username'])
        self.assertEqual(['TEST-CLOUD-02'], [d['hardware_number'] for d in r['data']['ecoplug_devices']])

    async def test_empty_plug_selection_is_not_discovery_failure(self):
        for values in ({}, {"ecoplug_selected": []}):
            with self.subTest(values=values):
                f, page = await self.cloud(device="ecoplug")
                self.assertNotIn("ecoplug_selected", page["data_schema"]({}))
                error = await self.submit(f, page, **values)
                self.assertEqual(error["step_id"], "ecoplug_select")
                self.assertEqual(error["errors"], {"base": "no_devices_selected"})
                f.async_set_unique_id.assert_not_awaited()
                result = await self.submit(f, error, ecoplug_selected=["TEST-CLOUD-02"])
                self.assertEqual(result["type"], "create_entry")
                self.assertEqual(
                    result["data"]["ecoplug_devices"],
                    [{"hardware_number": "TEST-CLOUD-02", "name": ""}],
                )

    async def test_cloud_login_errors_allow_retry_back_and_cancel(self):
        for device in ('ecomain', 'ecoplug'):
            for error in ('auth_failed', 'cannot_connect', 'no_devices_found'):
                for action in ('retry', 'back', 'cancel'):
                    with self.subTest(device=device, error=error, action=action):
                        f = self.flow()
                        api = types.SimpleNamespace(
                            generate_token=AsyncMock(return_value='fake-token'),
                            get_hardware_list=AsyncMock(return_value=[]))
                        f._cloud_api = api
                        if error == 'auth_failed':
                            api.generate_token.side_effect = self.cloud_client.EnecessAuthError('offline auth failure')
                        elif error == 'cannot_connect':
                            api.generate_token.side_effect = OSError('offline network failure')
                        r = await f.async_step_user()
                        r = await self.submit(f, r, device_type=device)
                        if device == 'ecomain':
                            r = await self.submit(f, r, mode='cloud')
                        r = await self.submit(f, r, username='user@example.invalid', password='fake-password')
                        self.assertEqual('form', r['type'])
                        self.assertEqual(device + '_cloud_login', r['step_id'])
                        self.assertEqual(error, r['errors']['base'])
                        if action == 'retry':
                            api.generate_token.side_effect = None
                            api.get_hardware_list.return_value = [{'id': 1, 'hardware_number': 'TEST-CLOUD-01'}]
                            r = await self.submit(f, r, username='corrected@example.invalid', password='corrected-password')
                            self.assertEqual('ecomain_cloud_master' if device == 'ecomain' else 'ecoplug_select', r['step_id'])
                            self.assertEqual('corrected@example.invalid', f._cloud_username)
                        else:
                            before = api.generate_token.await_count
                            r = await self.submit(f, r, flow_action=action)
                            self.assertEqual(before, api.generate_token.await_count)
                            if action == 'back':
                                self.assertEqual('ecomain_mode' if device == 'ecomain' else 'user', r['step_id'])
                            else:
                                self.assertEqual('abort', r['type'])
                                self.assertEqual('user_cancelled', r['reason'])
                        f.async_set_unique_id.assert_not_awaited()

    async def test_cloud_master_errors_allow_retry_back_and_cancel(self):
        masters = [
            {'id': 42, 'name': 'Roof', 'hardware_number': 'TEST-CLOUD-42'},
            {'id': 17, 'name': 'Roof', 'hardware_number': 'TEST-CLOUD-17'},
        ]
        for exception in (self.cloud_client.EnecessAuthError('offline auth failure'), OSError('offline network failure')):
            for action in ('retry', 'back', 'cancel'):
                with self.subTest(exception=type(exception).__name__, action=action):
                    f, r = await self.cloud(fail=exception, records=masters)
                    hardware = f._cloud_api.get_hardware_list
                    self.assertEqual('42', r['data_schema']({})['ecomain_cloud_master_id'])
                    with self.assertRaises(vol.Invalid):
                        r['data_schema']({'ecomain_cloud_master_id': '999'})
                    self.assertEqual(1, hardware.await_count)
                    r = await self.submit(f, r, ecomain_cloud_master_id='17')
                    hardware.assert_awaited_with('fake-token', hardware_type=1, parent_id=17)
                    self.assertEqual('form', r['type'])
                    self.assertEqual('ecomain_cloud_master', r['step_id'])
                    expected = 'auth_failed' if isinstance(exception, self.cloud_client.EnecessAuthError) else 'cannot_connect'
                    self.assertEqual(expected, r['errors']['base'])
                    master = next(key for key in r['data_schema'].schema if str(key) == 'ecomain_cloud_master_id')
                    self.assertIsInstance(master, vol.Required)
                    self.assertEqual('17', r['data_schema']({})['ecomain_cloud_master_id'])
                    self.assertEqual(2, hardware.await_count)
                    if action == 'retry':
                        hardware.side_effect = None
                        hardware.return_value = []
                        r = await self.submit(f, r)
                        hardware.assert_awaited_with('fake-token', hardware_type=1, parent_id=17)
                        self.assertEqual(3, hardware.await_count)
                        self.assertEqual('ecomain_cloud_confirm', r['step_id'])
                        r = await self.submit(f, r)
                        r = await self.submit(f, r, measurement_types=['power'])
                        r = await self.submit(f, r, extra_action='finish')
                        self.assertEqual('create_entry', r['type'])
                        self.assertEqual('TEST-CLOUD-17', r['data']['ecomain_serial'])
                    else:
                        r = await self.submit(f, r, flow_action=action)
                        self.assertEqual(2, hardware.await_count)
                        if action == 'back':
                            self.assertEqual('ecomain_cloud_login', r['step_id'])
                        else:
                            self.assertEqual('abort', r['type'])
                            self.assertEqual('user_cancelled', r['reason'])
                        f.async_set_unique_id.assert_not_awaited()

    async def test_local_device_change_discards_completed_extra_and_drafts(self):
        f, r = await self.local('manual', ['1'])
        r = await self.submit(f, r, extra_action='add_formula')
        r = await self.submit(f, r, extra_entity_name='Audited', extra_formula_result_type='power')
        r = await self.submit(f, r, extra_formula_sources_power=['main_l1_power_rt'])
        r = await self.submit(f, r, extra_formula_expression='a')
        for unused in range(4):
            r = await self.submit(f, r, flow_action='back')
        r = await self.submit(f, r, ecomain_host='192.0.2.11', ecomain_serial='TEST-AUDIT-02')
        self.assertEqual([], f._extra_entities)
        self.assertIsNone(f._measurement_types)
        r = await self.submit(f, r)
        self.assertEqual('5', r['data_schema']({})['local_update_interval'])
        r = await self.submit(f, r, ecomain_selected_slaves=[])
        r = await self.submit(f, r, measurement_types=['voltage'])
        r = await self.submit(f, r, extra_action='finish')
        self.assertEqual('TEST-AUDIT-02', r['data']['ecomain_serial'])
        self.assertEqual('192.0.2.11', r['data']['ecomain_host'])
        self.assertEqual([], r['options']['extra_entities'])
        self.assertEqual(['voltage'], r['options']['measurement_types'])
        self.assertNotIn('local_update_interval', r['options'])

    async def test_manual_validation_error_retry_and_navigation(self):
        for back in (False, True):
            with self.subTest(back=back):
                f = self.flow()
                r = await f.async_step_user()
                r = await self.submit(f, r, device_type='ecomain')
                r = await self.submit(f, r, mode='manual')
                r = await self.submit(f, r, ecomain_serial='TEST-ERROR-01', ecomain_host='192.0.2.10')
                f._async_validate_local_device = AsyncMock(return_value={'base': 'cannot_connect'})
                r = await self.submit(f, r)
                self.assertEqual('cannot_connect', r['errors']['base'])
                self.assertNotIn('modbus_polling', r['data_schema'].schema)
                self.assertNotIn('local_update_interval', r['data_schema'].schema)
                if back:
                    r = await self.submit(f, r, flow_action='back')
                    self.assertEqual('ecomain_local_confirm', r['step_id'])
                f._async_validate_local_device.assert_awaited_once()

                async def validate(host, port):
                    f._ecomain_local_config.update(
                        ecomain_online_slaves=[], ecomain_firmware_version=139
                    )

                f._async_validate_local_device = AsyncMock(side_effect=validate)
                r = await self.submit(f, r)
                self.assertEqual('ecomain_local_setup', r['step_id'])
                self.assertFalse(r.get('errors'))
                self.assertNotIn('ecomain_selected_slaves', r['data_schema']({}))
                r = await self.submit(f, r, local_update_interval='30')
                self.assertEqual('measurement_types_local', r['step_id'])
                r = await self.submit(f, r, measurement_types=['power'])
                r = await self.submit(f, r, extra_action='finish')
                self.assertEqual('create_entry', r['type'])
                self.assertEqual(30, r['options']['local_update_interval'])
                f._async_validate_local_device.assert_awaited_once()

    async def test_scan_no_devices_retry(self):
        f = self.flow()
        f._async_mdns_scan = AsyncMock(side_effect=[[], [self.local_flow.DiscoveredDevice('TEST-SCAN-01', 'audit.local', 'audit', '192.0.2.10')]])
        r = await f.async_step_user()
        r = await self.submit(f, r, device_type='ecomain')
        r = await self.submit(f, r, mode='auto')
        self.assertEqual('no_devices_found', r['errors']['base'])
        self.assertEqual(r["data_schema"]({})["flow_action"], "retry")
        r = await self.submit(f, r)
        self.assertEqual('ecomain_auto_scan', r['step_id'])
        self.assertEqual(r["data_schema"]({})["flow_action"], "continue")
        r = await self.submit(f, r, ecomain_serial='TEST-SCAN-01')
        self.assertEqual('ecomain_local_confirm', r['step_id'])
        self.assertEqual(f._async_mdns_scan.await_count, 2)

    async def test_empty_scan_navigation_does_not_rescan(self):
        for action in ("back", "cancel"):
            with self.subTest(action=action):
                f = self.flow()
                f._async_mdns_scan = AsyncMock(return_value=[])
                r = await f.async_step_user()
                r = await self.submit(f, r, device_type="ecomain")
                r = await self.submit(f, r, mode="auto")
                self.assertEqual(r["errors"], {"base": "no_devices_found"})
                r = await self.submit(f, r, flow_action=action)
                if action == "back":
                    self.assertEqual(r["step_id"], "ecomain_mode")
                else:
                    self.assertEqual(r["type"], "abort")
                    self.assertEqual(r["reason"], "user_cancelled")
                f._async_mdns_scan.assert_awaited_once()

    async def test_changed_auto_mode_survives_empty_scan_then_retry_and_finish(self):
        f, r = await self.local('manual', [])
        for unused in range(5):
            r = await self.submit(f, r, flow_action='back')
        self.assertEqual('ecomain_mode', r['step_id'])
        f._async_mdns_scan = AsyncMock(side_effect=[[], [self.local_flow.DiscoveredDevice(
            'TEST-RETRY-AUTO-01', 'retry.local', 'retry-service', '192.0.2.20')]])
        r = await self.submit(f, r, mode='auto')
        self.assertEqual('ecomain_auto_scan', r['step_id'])
        self.assertEqual('no_devices_found', r['errors']['base'])
        r = await self.submit(f, r)
        self.assertEqual('ecomain_auto_scan', r['step_id'])
        r = await self.submit(f, r, ecomain_serial='TEST-RETRY-AUTO-01')
        r = await self.submit(f, r)
        self.assertEqual('ecomain_local_setup', r['step_id'])
        self.assertEqual('5', r['data_schema']({})['local_update_interval'])
        r = await self.submit(f, r)
        self.assertEqual('measurement_types_local', r['step_id'])
        r = await self.submit(f, r, measurement_types=['power'])
        r = await self.submit(f, r, extra_action='finish')
        self.assertEqual('create_entry', r['type'])
        self.assertEqual('auto', r['data']['mode'])
        self.assertEqual('TEST-RETRY-AUTO-01', r['data']['ecomain_serial'])
        self.assertEqual('192.0.2.20', r['data']['ecomain_host'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
