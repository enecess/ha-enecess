"""Standalone smoke tests against installed Home Assistant, without HA stubs.

Run with: python -m unittest discover -s tests/compatibility -v
Network clients and platform forwarding are mocked. Core, config entries,
registries, selectors, coordinators and entity classes are real HA objects.
These tests do not exercise full platform registration or recorder restore.
"""

from datetime import timedelta
import importlib
import json
from pathlib import Path
import tempfile
from types import MappingProxyType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from aiohttp.resolver import ThreadedResolver

from custom_components import enecess
from custom_components.enecess import const as c
from custom_components.enecess.clients.cloud import EnecessApi
from custom_components.enecess.clients.modbus import EnecessModbusClient
from custom_components.enecess.config_flow import ConfigFlow
from custom_components.enecess.ecomain import const as ecomain
from custom_components.enecess.flows.options import EnecessOptionsFlow
import homeassistant
from homeassistant import loader
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import (
    ConfigEntries,
    ConfigEntry,
    ConfigEntryState,
    current_entry,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry, entity_registry, frame
from homeassistant.helpers.data_entry_flow import FlowManagerResourceView
from homeassistant.helpers.translation import async_get_translations
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

SERIAL = "FICTIONAL-COMPAT-MAIN-001"
PLUG_SERIAL = "FICTIONAL-COMPAT-PLUG-001"
PLUG = {"hardware_number": PLUG_SERIAL, "name": "Compatibility plug"}
GET_HARDWARE_LIST = EnecessApi.get_hardware_list


class FixtureResolver(ThreadedResolver):
    """Provide HA's resolver lifecycle without multicast discovery."""

    async def real_close(self):
        await self.close()


def device_info_fields(info: device_registry.DeviceInfo):
    """Return only explicitly set fields across HA's dict and dataclass versions."""
    return info if isinstance(info, dict) else info.as_dict()


def entry_data(kind):
    data = {
        c.CONST_DEVICE_TYPE: c.CONST_DEVICE_ECOMAIN,
        c.CONST_ADD_MODE: c.CONST_ADD_MODE_CLOUD,
        ecomain.CONST_ECOMAIN_SERIAL: SERIAL,
        c.CONST_CLOUD_USERNAME: "compatibility@example.invalid",
        c.CONST_CLOUD_PASSWORD: "fictional-password",
        c.CONST_CLOUD_TOKEN: "fictional-token",
        ecomain.CONST_ECOMAIN_SELECTED_SLAVES: [],
        ecomain.CONST_ECOMAIN_CLOUD_SLAVE_MAP: {},
    }
    if kind == "local":
        data.update(
            {
                c.CONST_ADD_MODE: c.CONST_ADD_MODE_LOCAL,
                ecomain.CONST_ECOMAIN_HOST: "192.0.2.1",
                ecomain.CONST_ECOMAIN_PORT: 502,
                ecomain.CONST_ECOMAIN_FIRMWARE_VERSION: 139,
            }
        )
    elif kind == "plug":
        data.update(
            {
                c.CONST_DEVICE_TYPE: c.CONST_DEVICE_ECOPLUG,
                c.CONST_ECOPLUG_DEVICES: [PLUG],
            }
        )
    return data


class RealHARuntimeFixture(unittest.IsolatedAsyncioTestCase):
    """Provide real HA objects with isolated, fictional network boundaries."""

    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.hass = HomeAssistant(self.temp.name)
        frame.async_setup(self.hass)
        self.hass.config_entries = ConfigEntries(self.hass, {})
        await self.hass.config_entries.async_initialize()
        if hasattr(device_registry, "async_setup"):
            device_registry.async_setup(self.hass)
        await device_registry.async_load(self.hass)
        await entity_registry.async_load(self.hass)
        self.entries = []
        # Avoid starting multicast discovery merely to create an HTTP session.
        self.resolver = FixtureResolver()
        context = patch(
            "homeassistant.helpers.aiohttp_client._async_make_resolver",
            return_value=self.resolver,
        )
        context.start()
        self.addCleanup(context.stop)
        # All calls at the network boundary are intercepted, including discovery.
        self.mocks = {}
        methods = {
            EnecessApi: {
                "generate_token": "fictional-token",
                "get_hardware_list": [PLUG],
                "get_passageway": {
                    "household_electricity": {"power": 120.0, "energy": 2.0},
                    "ch_info": [{"ch_number": 0, "power": 25.0, "energy": 0.5}],
                },
                "get_plug_data": {
                    "data": [
                        {
                            "time": "2026-01-01T00:00:00Z",
                            "power": 42.0,
                            "total_energy": 12.5,
                        }
                    ]
                },
                "get_plug_state": {
                    "response": {"data": {"p": [{"id": 106, "val": 1}]}}
                },
                "control_plug": None,
            },
            EnecessModbusClient: {"async_set_target": None, "async_close": None},
        }
        for cls, names in methods.items():
            for name, value in names.items():
                mock = AsyncMock(return_value=value)
                self.mocks[name] = mock
                context = patch.object(cls, name, mock)
                context.start()
                self.addCleanup(context.stop)

        async def read_registers(address, count, **kwargs):
            values = (
                [139]
                if address == ecomain.CONF_ECOMAIN_FIRMWARE_VERSION_REGISTER
                else [0] * count
            )
            return SimpleNamespace(registers=values)

        context = patch.object(
            EnecessModbusClient,
            "read_holding_registers",
            AsyncMock(side_effect=read_registers),
        )
        self.mocks["read_holding_registers"] = context.start()
        self.addCleanup(context.stop)

    async def asyncTearDown(self):
        for entry in self.entries:
            await entry._async_process_on_unload(self.hass)
        await self.hass.async_stop(force=True)
        await self.hass.async_block_till_done()
        await self.resolver.close()
        self.temp.cleanup()

    def make_entry(self, kind, *, state=ConfigEntryState.SETUP_IN_PROGRESS):
        entry = ConfigEntry(
            domain=c.DOMAIN,
            title="Compatibility fixture",
            version=1,
            minor_version=1,
            data=entry_data(kind),
            options={},
            source="user",
            unique_id=f"compatibility-{kind}",
            discovery_keys=MappingProxyType({}),
            subentries_data=[],
            state=state,
        )
        # Register without initiating HA's integration-loader setup pipeline.
        self.hass.config_entries._entries[entry.entry_id] = entry
        self.entries.append(entry)
        return entry

    def register_integration(self):
        loader.async_setup(self.hass)
        path = Path(enecess.__file__).parent
        self.hass.data[loader.DATA_INTEGRATIONS][c.DOMAIN] = loader.Integration(
            self.hass,
            "custom_components.enecess",
            path,
            json.loads((path / "manifest.json").read_text()),
            {child.name for child in path.iterdir()},
        )


class RealHARuntimeTests(RealHARuntimeFixture):
    """Exercise the integration against an installed HA release."""

    async def test_platforms_explicitly_delegate_update_limits_to_coordinators(self):
        for name in ("sensor", "switch"):
            with self.subTest(platform=name):
                platform = importlib.import_module(f"custom_components.enecess.{name}")
                self.assertEqual(getattr(platform, "PARALLEL_UPDATES", None), 0)

    async def test_all_production_modules_import_real_ha(self):
        self.assertTrue(homeassistant.__file__)
        root = Path(enecess.__file__).parent
        modules = []
        for source in sorted(root.rglob("*.py")):
            relative = source.relative_to(root).with_suffix("")
            parts = list(relative.parts)
            if parts[-1] == "__init__":
                parts.pop()
            name = ".".join(["custom_components.enecess", *parts])
            with self.subTest(module=name):
                modules.append(importlib.import_module(name))
        self.assertGreater(len(modules), 15)

    async def test_config_flow_real_selector_schemas(self):
        flow = ConfigFlow()
        flow.hass = self.hass
        flow.context = {"source": "user"}
        result = await flow.async_step_user()
        self.assertEqual(result["type"], "form")
        self.assertEqual(
            result["data_schema"]({c.CONST_DEVICE_TYPE: c.CONST_DEVICE_ECOMAIN}),
            {c.CONST_DEVICE_TYPE: c.CONST_DEVICE_ECOMAIN},
        )
        result = await flow.async_step_user(
            {c.CONST_DEVICE_TYPE: c.CONST_DEVICE_ECOMAIN}
        )
        self.assertEqual(result["step_id"], "ecomain_mode")
        result["data_schema"]({c.CONST_ADD_MODE: c.CONST_ADD_MODE_CLOUD})
        result = await flow.async_step_ecomain_mode(
            {c.CONST_ADD_MODE: c.CONST_ADD_MODE_CLOUD}
        )
        self.assertEqual(result["step_id"], "ecomain_cloud_login")
        result["data_schema"](
            {
                c.CONST_CLOUD_USERNAME: "compatibility@example.invalid",
                c.CONST_CLOUD_PASSWORD: "fictional-password",
            }
        )

    async def test_options_flow_local_schema(self):
        entry = self.make_entry("local")
        flow = ConfigFlow.async_get_options_flow(entry)
        flow.hass = self.hass
        flow.handler = entry.entry_id
        flow.context = {}
        result = await flow.async_step_init()
        self.assertEqual(result["type"], "form")
        self.assertFalse(result["errors"])
        result["data_schema"](
            {ecomain.CONST_EXTRA_ACTION: ecomain.CONST_EXTRA_ACTION_FINISH}
        )
        measurement = await flow.async_step_measurement_types()
        self.assertEqual(measurement["step_id"], "measurement_types_local")
        self.assertTrue(measurement["data_schema"]({})[ecomain.CONST_MEASUREMENT_TYPES])

    async def test_options_host_keeps_legacy_local_root(self):
        entry = self.make_entry("local")
        data = dict(entry.data)
        del data["mode"]
        original = {"local_update_interval": 30}
        self.hass.config_entries.async_update_entry(
            entry, data=data, options=original.copy()
        )
        flow = ConfigFlow.async_get_options_flow(entry)
        self.assertIsInstance(flow, EnecessOptionsFlow)
        flow.hass = self.hass
        flow.handler = entry.entry_id
        flow.context = {}
        menu = await flow.async_step_init()
        self.assertEqual(menu["step_id"], "ecomain_local_options")
        self.assertFalse(menu["errors"])
        result = await flow.async_step_ecomain_local_options(
            menu["data_schema"]({"extra_action": "cancel", "local_update_interval": "5"})
        )
        self.assertEqual(result["reason"], "user_cancelled")
        self.assertEqual(dict(entry.options), original)

    async def test_options_overview_matches_setup_mode_in_each_language(self):
        self.register_integration()
        self.hass.config.language = "en"
        entry = self.make_entry("local")
        config_entries = self.hass.config_entries
        manager = config_entries.options
        self.mocks["get_hardware_list"].side_effect = [
            [{"id": 1, "hardware_number": SERIAL}],
            [],
        ]
        for mode in ("manual", "auto", "cloud", "local", None):
            data = entry_data("cloud" if mode == "cloud" else "local")
            if mode is None:
                del data["mode"]
            else:
                data["mode"] = mode
            config_entries.async_update_entry(entry, data=data)
            with patch(
                "homeassistant.config_entries._async_get_flow_handler",
                AsyncMock(return_value=ConfigFlow),
            ):
                form = await manager.async_init(entry.entry_id)
            self.assertFalse(form["errors"])
            for language, local in {
                "en": "Local",
                "zh-Hans": "本地",
                "de": "Lokal",
                "fr": "Local",
                "it": "Locale",
                "pl": "Lokalnie",
            }.items():
                with self.subTest(mode=mode, language=language):
                    options = await async_get_translations(
                        self.hass, language, "options", {c.DOMAIN}
                    )
                    selectors = await async_get_translations(
                        self.hass, language, "selector", {c.DOMAIN}
                    )
                    expected_mode = (
                        local
                        if mode in ("local", None)
                        else selectors[f"component.enecess.selector.mode.options.{mode}"]
                    )
                    key = f"component.enecess.options.step.{form['step_id']}.description"
                    lines = options[key].format_map(
                        form["description_placeholders"]
                    ).splitlines()
                    self.assertEqual(len(lines), 4)
                    self.assertIn("ecoMain", lines[0])
                    self.assertTrue(lines[1].endswith(expected_mode), lines[1])
                    self.assertIn(SERIAL, lines[2])
                    self.assertTrue(lines[3].endswith("0"), lines[3])
                    if language == "en":
                        self.assertEqual(
                            lines,
                            [
                                "- Device Type: ecoMain",
                                f"- Add Method: {expected_mode}",
                                f"- ecoMain Serial Number: {SERIAL}",
                                "- Configured Extra Entities: 0",
                            ],
                        )
            result = await manager.async_configure(
                form["flow_id"], {"extra_action": "finish"}
            )
            self.assertEqual(result["type"], "create_entry")
            self.assertEqual(entry.data, data)

    async def test_local_polling_interval_persists_and_applies_after_reload(self):
        self.register_integration()
        self.hass.config.components.add(c.DOMAIN)
        config_entries = self.hass.config_entries
        options = config_entries.options
        manager = config_entries.flow

        def assert_polling_controls(form, seconds, action):
            controls = FlowManagerResourceView(None)._prepare_result_json(form)["data_schema"]
            names = [control["name"] for control in controls]
            self.assertNotIn("modbus_polling", names)
            self.assertNotIn("ecomain_selected_slaves", names)
            self.assertEqual(names[-2:], ["local_update_interval", action])
            dropdown = controls[-2]
            self.assertTrue(dropdown["required"])
            self.assertEqual(dropdown["default"], seconds)
            select = dropdown["selector"]["select"]
            self.assertEqual(select["mode"], "dropdown")
            self.assertEqual(select["translation_key"], "local_update_interval")
            self.assertEqual(select["options"], ["1", "5", "10", "30", "60"])

        with (
            patch(
                "homeassistant.config_entries._async_get_flow_handler",
                AsyncMock(return_value=ConfigFlow),
            ),
            patch.object(config_entries, "async_forward_entry_setups", AsyncMock()),
            patch.object(
                config_entries, "async_unload_platforms", AsyncMock(return_value=True)
            ),
        ):
            form = await manager.async_init(c.DOMAIN, context={"source": "user"})
            flow_id = form["flow_id"]
            for values in (
                {"device_type": "ecomain"},
                {"mode": "manual"},
                {"ecomain_host": "192.0.2.1", "ecomain_serial": SERIAL},
                {},
            ):
                form = await manager.async_configure(flow_id, values)
            self.assertEqual(form["step_id"], "ecomain_local_setup")
            assert_polling_controls(form, "5", "flow_action")
            form = await manager.async_configure(flow_id, {"local_update_interval": "30"})
            self.assertEqual(form["step_id"], "measurement_types_local")
            await manager.async_configure(flow_id, {"measurement_types": ["power"]})
            result = await manager.async_configure(flow_id, {"extra_action": "finish"})
            self.assertEqual(result["type"], "create_entry")
            entry = result["result"]
            self.entries.append(entry)
            self.assertIs(entry.state, ConfigEntryState.LOADED)
            self.assertIs(type(entry.options["local_update_interval"]), int)
            self.assertEqual(entry.options["local_update_interval"], 30)
            coordinator = entry.runtime_data.coordinator
            self.assertEqual(coordinator.update_interval, timedelta(seconds=30))

            form = await options.async_init(entry.entry_id)
            self.assertEqual(form["step_id"], "init")
            assert_polling_controls(form, "30", "extra_action")
            result = await options.async_configure(
                form["flow_id"], {"local_update_interval": "60"}
            )
            self.assertEqual(result["type"], "create_entry")
            self.assertIs(type(entry.options["local_update_interval"]), int)
            self.assertEqual(entry.options["local_update_interval"], 60)
            await self.hass.async_block_till_done()

            self.assertIs(entry.state, ConfigEntryState.LOADED)
            self.assertIsNot(entry.runtime_data.coordinator, coordinator)
            self.assertEqual(
                entry.runtime_data.coordinator.update_interval, timedelta(seconds=60)
            )
            form = await options.async_init(entry.entry_id)
            assert_polling_controls(form, "60", "extra_action")
            options.async_abort(form["flow_id"])
            self.assertTrue(await config_entries.async_unload(entry.entry_id))

    async def test_options_flow_plug_schema(self):
        flow = ConfigFlow.async_get_options_flow(self.make_entry("plug"))
        flow.hass = self.hass
        flow.context = {}
        result = await flow.async_step_init()
        self.assertEqual(result["step_id"], "ecoplug_select")
        self.assertFalse(result["errors"])
        self.assertEqual(
            result["data_schema"]({})[c.CONST_ECOPLUG_SELECTED], [PLUG_SERIAL]
        )

    async def test_real_options_manager_keeps_saved_plugs_until_deselected(self):
        self.register_integration()
        entry = self.make_entry("plug")
        config_entries = self.hass.config_entries
        manager = config_entries.options
        devices = device_registry.async_get(self.hass)
        entities = entity_registry.async_get(self.hass)
        missing_serial = "FICTIONAL-COMPAT-PLUG-MISSING"
        new_serial = "FICTIONAL-COMPAT-PLUG-NEW"
        missing = {"hardware_number": missing_serial, "name": "Saved bedroom plug"}
        found = {**PLUG, "name": "Discovered kitchen plug"}
        saved_data = {**entry.data, c.CONST_ECOPLUG_DEVICES: [PLUG, missing]}
        config_entries.async_update_entry(entry, data=saved_data)
        device = devices.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(c.DOMAIN, f"ecoplug:{missing_serial}:mode_cloud")},
        )
        devices.async_update_device(device.id, name_by_user="Bedside lamp")
        switch = entities.async_get_or_create(
            "switch",
            c.DOMAIN,
            f"ecoplug:{missing_serial}:switch:mode_cloud",
            config_entry=entry,
            device_id=device.id,
            suggested_object_id="bedroom_plug",
        )
        switch = entities.async_update_entity(
            switch.entity_id,
            new_entity_id="switch.bedside_lamp",
            name="Bedside lamp switch",
        )

        with (
            patch(
                "homeassistant.config_entries._async_get_flow_handler",
                AsyncMock(return_value=ConfigFlow),
            ),
            patch.object(EnecessApi, "get_hardware_list", GET_HARDWARE_LIST),
            patch.object(
                EnecessApi,
                "_request_payload",
                side_effect=[
                    [],
                    [found, None, {"hardware_number": new_serial, "name": "New plug"}, PLUG],
                    [found],
                ],
            ),
        ):
            retry = await manager.async_init(entry.entry_id)
            self.assertEqual(retry["errors"], {"base": "no_devices_found"})
            self.assertEqual(retry["data_schema"]({}), {"flow_action": "retry"})
            self.assertEqual(entry.data, saved_data)
            self.assertEqual(entities.async_get(switch.entity_id).id, switch.id)

            form = await manager.async_configure(
                retry["flow_id"], {"flow_action": "retry"}
            )
            self.assertEqual(form["step_id"], "ecoplug_select")
            self.assertEqual(form["errors"], {})
            defaults = form["data_schema"]({})
            result = await manager.async_configure(form["flow_id"], defaults)
            self.assertEqual(result["type"], "create_entry")
            self.assertEqual(entities.async_get(switch.entity_id), switch)
            self.assertEqual(devices.async_get(device.id).name_by_user, "Bedside lamp")
            self.assertEqual(entry.data[c.CONST_ECOPLUG_DEVICES], [found, missing])
            self.assertEqual(
                defaults[c.CONST_ECOPLUG_SELECTED], [PLUG_SERIAL, missing_serial]
            )
            select = form["data_schema"].schema[c.CONST_ECOPLUG_SELECTED]
            self.assertEqual(
                {option["value"]: option["label"] for option in select.config["options"]},
                {
                    PLUG_SERIAL: f"Discovered kitchen plug（{PLUG_SERIAL}）",
                    new_serial: f"New plug（{new_serial}）",
                    missing_serial: f"Saved bedroom plug（{missing_serial}）",
                },
            )
            form = await manager.async_init(entry.entry_id)
            self.assertEqual(
                form["data_schema"]({})[c.CONST_ECOPLUG_SELECTED],
                [PLUG_SERIAL, missing_serial],
            )
            result = await manager.async_configure(
                form["flow_id"],
                {c.CONST_ECOPLUG_SELECTED: [PLUG_SERIAL], "flow_action": "save"},
            )
        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(entry.data[c.CONST_ECOPLUG_DEVICES], [found])
        self.assertIsNone(devices.async_get(device.id))
        self.assertIsNone(entities.async_get(switch.entity_id))

    async def exercise_entry(self, kind):
        entry = self.make_entry(kind)
        token = current_entry.set(entry)
        self.addCleanup(current_entry.reset, token)
        with (
            patch.object(
                ConfigEntries, "async_forward_entry_setups", new_callable=AsyncMock
            ) as forward,
            patch.object(
                ConfigEntries,
                "async_unload_platforms",
                new_callable=AsyncMock,
                return_value=True,
            ) as unload,
        ):
            self.assertTrue(await enecess.async_setup_entry(self.hass, entry))
            forward.assert_awaited_once_with(entry, enecess.PLATFORMS)
            coordinator = entry.runtime_data.coordinator
            self.assertIsInstance(coordinator, DataUpdateCoordinator)
            self.assertTrue(coordinator.last_update_success)
            self.assertTrue(coordinator.data)
            entities = []
            sensor = importlib.import_module("custom_components.enecess.sensor")
            switch = importlib.import_module("custom_components.enecess.switch")
            await sensor.async_setup_entry(self.hass, entry, entities.extend)
            await switch.async_setup_entry(self.hass, entry, entities.extend)
            self.assertTrue(entities)
            self.assertEqual(
                len({entity.unique_id for entity in entities}), len(entities)
            )
            for entity in entities:
                fields = device_info_fields(entity.device_info)
                self.assertTrue(fields["identifiers"])
                self.assertIsInstance(entity, (SensorEntity, SwitchEntity))
            if kind == "plug":
                self.assertEqual(coordinator.update_interval, timedelta(seconds=60))
                self.assertEqual(len(entities), 3)
                self.assertEqual(
                    [entity.native_value for entity in entities[:2]], [42.0, 12.5]
                )
                self.assertTrue(all(entity.available for entity in entities))
                control = entities[-1]
                self.assertTrue(control.is_on)
                await control.async_turn_off()
                self.assertFalse(control.is_on)
                await control.async_turn_on()
                self.assertTrue(control.is_on)
                self.assertEqual(self.mocks["control_plug"].await_count, 2)
            elif kind == "local":
                self.assertEqual(coordinator.firmware_version, 139)
                self.assertTrue(
                    all(value == 0.0 for value in coordinator.data.values())
                )
                self.assertTrue(all(entity.available for entity in entities))
            else:
                self.assertEqual(coordinator.update_interval, timedelta(seconds=60))
                self.assertEqual(coordinator.data["main_all_power_avg_1m"], 120.0)
            self.assertTrue(await enecess.async_unload_entry(self.hass, entry))
            unload.assert_awaited_once_with(entry, enecess.PLATFORMS)
            self.assertIsNone(getattr(entry, "runtime_data", None))
            if kind == "local":
                self.mocks["async_close"].assert_awaited_once()

    async def test_ecomain_local_setup_entities_unload(self):
        await self.exercise_entry("local")

    async def test_ecomain_cloud_setup_entities_unload(self):
        await self.exercise_entry("cloud")

    async def test_ecoplug_cloud_setup_control_unload(self):
        await self.exercise_entry("plug")


if __name__ == "__main__":
    unittest.main()
