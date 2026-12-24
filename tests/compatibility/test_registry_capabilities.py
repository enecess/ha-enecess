"""Keep real HA registry settings when selected measurements become unsupported."""

from datetime import timedelta
import logging
from types import SimpleNamespace

from homeassistant.helpers import device_registry, entity_registry
from homeassistant.helpers.entity_platform import EntityPlatform

from custom_components.enecess import sensor as sensor_platform
from custom_components.enecess.config_flow import ConfigFlow
from custom_components.enecess.ecomain.access.cloud.coordinator import (
    EcoMainCloudCoordinator,
)
from custom_components.enecess.ecomain.access.local.coordinator import (
    EcoMainModbusCoordinator,
)
from custom_components.enecess.ecomain.identity import build_entry_sensor_unique_ids
from custom_components.enecess.ecomain.selection import build_entry_specs
from custom_components.enecess.registry import (
    async_remove_deselected_entries,
    async_remove_unconfigured_registry_entries,
)
from custom_components.enecess.runtime import EnecessRuntimeData
from test_runtime import PLUG_SERIAL, RealHARuntimeFixture, SERIAL, device_info_fields


class DeviceRegistryTests(RealHARuntimeFixture):
    async def test_eco_subs_and_extras_link_to_the_existing_or_new_master(self):
        self.register_integration()
        registry = device_registry.async_get(self.hass)
        entities = entity_registry.async_get(self.hass)
        scoped_registry = hasattr(registry, "async_get_device_by_identifier")
        for mode, only_children in (("local", False), ("cloud", False), ("local", True)):
            with self.subTest(mode=mode, only_children=only_children):
                entry = self.make_entry(mode)
                serial = f"{SERIAL}-{mode}-{only_children}"
                child_source = (
                    "sub1_ch1_power_avg_1m" if mode == "cloud" else "sub1_ch1_power_rt"
                )
                self.hass.config_entries.async_update_entry(
                    entry,
                    data={
                        **entry.data,
                        "ecomain_serial": serial,
                        "ecomain_selected_slaves": [1],
                    },
                    options={
                        "measurement_types": ["power"],
                        "extra_entities": [
                            {
                                "key": "extra_fictional_power",
                                "name": "Fictional child power",
                                "operation": "absolute",
                                "sources": [child_source],
                            }
                        ],
                    },
                )
                specs = build_entry_specs(entry.data, entry.options)
                if only_children:
                    specs = [spec for spec in specs if spec.device_index == 1]
                if mode == "cloud":
                    coordinator = EcoMainCloudCoordinator(self.hass, entry, api=None)
                else:
                    coordinator = EcoMainModbusCoordinator(self.hass, entry, None, specs)
                self.addAsyncCleanup(coordinator.async_shutdown)
                entry.runtime_data = SimpleNamespace(coordinator=coordinator)

                parent_identifier = ("enecess", f"ecomain:{serial}:mode_{mode}")
                child_identifier = ("enecess", f"ecomain:{serial}:sub_1:mode_{mode}")
                if scoped_registry:
                    other = self.make_entry("local")
                    registry.async_get_or_create(
                        config_entry_id=other.entry_id, identifiers={parent_identifier}
                    )
                platform = EntityPlatform(
                    hass=self.hass,
                    logger=logging.getLogger(__name__),
                    domain="sensor",
                    platform_name="enecess",
                    platform=sensor_platform,
                    scan_interval=timedelta(seconds=30),
                    entity_namespace=None,
                )
                platform.config_entry = entry
                self.addAsyncCleanup(platform.async_reset)

                for reload in (False, True):
                    added = []
                    await sensor_platform.async_setup_entry(
                        self.hass, entry, added.extend
                    )
                    device_fields = (
                        device_info_fields(entity.device_info) for entity in added
                    )
                    child_fields = [
                        fields
                        for fields in device_fields
                        if child_identifier in fields["identifiers"]
                    ]
                    self.assertTrue(child_fields)
                    link_field = "via_device_id" if scoped_registry else "via_device"
                    for fields in child_fields:
                        self.assertIn(link_field, fields)
                    with self.assertNoLogs("homeassistant.helpers.frame", level="WARNING"):
                        await platform.async_add_entities(added)
                    owned = device_registry.async_entries_for_config_entry(
                        registry, entry.entry_id
                    )
                    self.assertEqual(len(owned), 2)
                    parent = next(
                        device for device in owned if parent_identifier in device.identifiers
                    )
                    child = next(
                        device for device in owned if child_identifier in device.identifiers
                    )
                    self.assertEqual(child.via_device_id, parent.id)
                    self.assertEqual(parent.name, f"ecoMain {serial} ({mode.title()})")
                    extra_id = (
                        f"ecomain:{serial}:sub_1:key_extra_fictional_power:mode_{mode}"
                    )
                    extra = next(entity for entity in added if entity.unique_id == extra_id)
                    stored = entities.async_get(extra.entity_id)
                    self.assertEqual(stored.device_id, child.id)
                    if reload:
                        self.assertEqual((parent.id, child.id, stored.id), before)
                        self.assertEqual(child.name_by_user, "Fictional custom ecoSub")
                        self.assertEqual(stored.name, "Fictional custom extra sensor")
                    else:
                        before = (parent.id, child.id, stored.id)
                        registry.async_update_device(
                            child.id, name_by_user="Fictional custom ecoSub"
                        )
                        entities.async_update_entity(
                            stored.entity_id, name="Fictional custom extra sensor"
                        )
                    await platform.async_reset()

    async def test_stale_eco_plug_cleanup_preserves_other_owners(self):
        self.register_integration()
        registry = device_registry.async_get(self.hass)
        entity_reg = entity_registry.async_get(self.hass)
        entry = self.make_entry("plug")
        other_entry = self.make_entry("plug")
        selected = registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={("enecess", f"ecoplug:{PLUG_SERIAL}:mode_cloud")},
        )
        stale = registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={("enecess", "ecoplug:FICTIONAL-REMOVED:mode_cloud")},
        )
        shared_identifiers = {("enecess", "ecoplug:FICTIONAL-SHARED:mode_cloud")}
        formerly_shared = registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers=shared_identifiers
        )
        other_device = registry.async_get_or_create(
            config_entry_id=other_entry.entry_id, identifiers=shared_identifiers
        )
        saved_switch = entity_reg.async_get_or_create(
            "switch",
            "enecess",
            f"ecoplug:{PLUG_SERIAL}:switch:mode_cloud",
            config_entry=entry,
            device_id=selected.id,
            suggested_object_id="my_eco_plug",
        )
        entity_reg.async_update_entity(
            saved_switch.entity_id, name="Fictional custom plug"
        )
        stale_switch = entity_reg.async_get_or_create(
            "switch",
            "enecess",
            "ecoplug:FICTIONAL-REMOVED:switch:mode_cloud",
            config_entry=entry,
            device_id=stale.id,
            suggested_object_id="old_eco_plug",
        )

        with self.assertNoLogs("homeassistant.helpers.frame", level="WARNING"):
            async_remove_unconfigured_registry_entries(self.hass, entry)
        self.assertIsNone(registry.async_get(stale.id))
        self.assertIsNone(entity_reg.async_get(stale_switch.entity_id))
        self.assertIsNotNone(registry.async_get(selected.id))
        self.assertEqual(
            entity_reg.async_get(saved_switch.entity_id).name, "Fictional custom plug"
        )
        self.assertIsNotNone(registry.async_get(other_device.id))
        if hasattr(registry, "async_get_device_by_identifier"):
            self.assertNotEqual(formerly_shared.id, other_device.id)
            self.assertIsNone(registry.async_get(formerly_shared.id))
        else:
            self.assertEqual(formerly_shared.id, other_device.id)

    async def test_ecomain_cleanup_keeps_other_owners_and_retained_identifiers(self):
        self.register_integration()
        devices = device_registry.async_get(self.hass)
        entities = entity_registry.async_get(self.hass)
        manager = self.hass.config_entries
        scoped_devices = hasattr(devices, "async_get_device_by_identifier")
        cases = (("local", "setup"), ("local", "options"), ("cloud", "options"))
        for mode, operation in cases:
            with self.subTest(mode=mode, operation=operation):
                entry = self.make_entry(mode)
                other_entry = self.make_entry(mode)
                serial = f"{SERIAL}-{mode}-{operation}"
                manager.async_update_entry(
                    entry,
                    data={**entry.data, "ecomain_serial": serial},
                    options={
                        "measurement_types": ["power"],
                        "ecomain_selected_slaves": [1, 2, 3],
                    },
                )
                manager.async_update_entry(
                    other_entry,
                    data={**other_entry.data, "ecomain_serial": serial},
                    options={
                        "measurement_types": ["power"],
                        "ecomain_selected_slaves": [1],
                    },
                )
                prefix = f"ecomain:{serial}"
                shared = devices.async_get_or_create(
                    config_entry_id=entry.entry_id,
                    identifiers={("enecess", f"{prefix}:sub_1:mode_{mode}")},
                )
                other_device = devices.async_get_or_create(
                    config_entry_id=other_entry.entry_id,
                    identifiers={("enecess", f"{prefix}:sub_1:mode_{mode}")},
                )
                if scoped_devices:
                    self.assertNotEqual(shared.id, other_device.id)
                else:
                    self.assertEqual(shared.id, other_device.id)
                devices.async_update_device(
                    other_device.id, name_by_user="Other user's device"
                )
                stale = devices.async_get_or_create(
                    config_entry_id=entry.entry_id,
                    identifiers={("enecess", f"{prefix}:sub_2:mode_{mode}")},
                )
                retained = devices.async_get_or_create(
                    config_entry_id=entry.entry_id,
                    identifiers={
                        ("enecess", f"{prefix}:mode_{mode}"),
                        ("enecess", f"{prefix}:sub_3:mode_{mode}"),
                    },
                )
                devices.async_update_device(retained.id, name_by_user="Custom ecoMain")
                power = "power_avg_1m" if mode == "cloud" else "power_rt"
                other_sensor = entities.async_get_or_create(
                    "sensor",
                    "enecess",
                    f"{prefix}:sub_1:key_sub1_ch1_{power}:mode_{mode}",
                    config_entry=other_entry,
                    device_id=other_device.id,
                )
                entities.async_update_entity(
                    other_sensor.entity_id, name="Other user's sensor"
                )
                own_stale = entities.async_get_or_create(
                    "sensor",
                    "enecess",
                    f"{prefix}:sub_3:key_sub3_ch1_{power}:mode_{mode}",
                    config_entry=entry,
                    device_id=retained.id,
                )
                previously_unconfigured = entities.async_get_or_create(
                    "sensor",
                    "enecess",
                    f"{prefix}:key_extra_retired:mode_{mode}",
                    config_entry=entry,
                    device_id=retained.id,
                )

                if operation == "setup":
                    manager.async_update_entry(
                        entry, options={**entry.options, "ecomain_selected_slaves": []}
                    )
                    async_remove_unconfigured_registry_entries(self.hass, entry)
                else:
                    flow = ConfigFlow.async_get_options_flow(entry)
                    flow.hass = self.hass
                    flow.handler = entry.entry_id
                    flow.context = {}
                    step = (
                        flow.async_step_ecomain_cloud_options
                        if mode == "cloud"
                        else flow.async_step_init
                    )
                    result = await step(
                        {"ecomain_selected_slaves": [], "extra_action": "finish"}
                    )
                    self.assertEqual(result["type"], "create_entry")
                    self.assertEqual(result["data"]["ecomain_selected_slaves"], [])

                with self.subTest(preserved="other device"):
                    device = devices.async_get(other_device.id)
                    self.assertIsNotNone(device)
                    self.assertEqual(device.name_by_user, "Other user's device")
                    if scoped_devices:
                        self.assertIsNone(devices.async_get(shared.id))
                with self.subTest(preserved="other sensor"):
                    entity = entities.async_get(other_sensor.entity_id)
                    self.assertIsNotNone(entity)
                    self.assertEqual(entity.id, other_sensor.id)
                    self.assertEqual(entity.device_id, other_device.id)
                    self.assertEqual(entity.name, "Other user's sensor")
                    self.assertEqual(entity.config_entry_id, other_entry.entry_id)
                with self.subTest(preserved="retained identifier"):
                    device = devices.async_get(retained.id)
                    self.assertIsNotNone(device)
                    self.assertEqual(device.name_by_user, "Custom ecoMain")
                with self.subTest(cleanup="stale selections"):
                    self.assertIsNone(devices.async_get(stale.id))
                    self.assertIsNone(entities.async_get(own_stale.entity_id))
                    existing = entities.async_get(previously_unconfigured.entity_id)
                    if operation == "setup":
                        self.assertIsNone(existing)
                    else:
                        self.assertIsNotNone(existing)
                        self.assertEqual(existing.id, previously_unconfigured.id)


class RegistryCapabilitiesTests(RealHARuntimeFixture):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.entry = self.make_entry("local")
        self.hass.config_entries.async_update_entry(
            self.entry,
            options={"measurement_types": ["power", "voltage"],
                     "ecomain_selected_slaves": [], "extra_entities": []},
        )
        self.registry = entity_registry.async_get(self.hass)
        registered = self.registry.async_get_or_create(
            "sensor", "enecess",
            f"ecomain:{SERIAL}:key_main_l1_voltage_rt:mode_local",
            config_entry=self.entry,
            suggested_object_id="my_existing_voltage",
        )
        self.record = self.registry.async_update_entity(
            registered.entity_id, name="My retained voltage",
            disabled_by=entity_registry.RegistryEntryDisabler.USER,
        )

    async def test_calibration_ids_survive_firmware_loss(self):
        manager = self.hass.config_entries
        entry = self.entry
        manager.async_update_entry(
            entry,
            options={
                **entry.options,
                "ecomain_selected_slaves": [4],
                "solar_calibration": {"mode": "auto"},
            },
        )
        records = []
        for key in ("solar_optimizable_power", "solar_baseline_power"):
            registered = self.registry.async_get_or_create(
                "sensor", "enecess", f"ecomain:{SERIAL}:sub_4:key_{key}:mode_local",
                config_entry=entry, suggested_object_id=key,
            )
            records.append(
                self.registry.async_update_entity(
                    registered.entity_id,
                    new_entity_id=f"sensor.my_{key}",
                    name=f"My {key}",
                    disabled_by=entity_registry.RegistryEntryDisabler.USER,
                )
            )
        for mode, version in (
            ("auto", 140), ("manual", 140), ("manual", 139), ("manual", None),
            ("manual", 140), ("auto", 139), ("auto", None), ("auto", 140),
        ):
            options = {**entry.options, "solar_calibration": {"mode": mode}}
            async_remove_deselected_entries(self.hass, entry, entry.data, options)
            manager.async_update_entry(
                entry, data={**entry.data, "ecomain_firmware_version": version}, options=options
            )
            async_remove_unconfigured_registry_entries(self.hass, entry)
            for record in records:
                current = self.registry.async_get(record.entity_id)
                self.assertIsNotNone(current)
                self.assertEqual(
                    (current.id, current.name, current.disabled_by),
                    (record.id, record.name, entity_registry.RegistryEntryDisabler.USER),
                )
            if version != 140:
                coordinator = EcoMainModbusCoordinator(
                    self.hass, entry, None, build_entry_specs(entry.data, entry.options)
                )
                self.addAsyncCleanup(coordinator.async_shutdown)
                entry.runtime_data = EnecessRuntimeData(coordinator)
                added = []
                await sensor_platform.async_setup_entry(self.hass, entry, added.extend)
                self.assertFalse(any(entity.name.startswith("solar_") for entity in added))

        gap, baseline = records
        for mode in ("direct", "off"):
            options = {**entry.options, "solar_calibration": {"mode": mode}}
            async_remove_deselected_entries(self.hass, entry, entry.data, options)
            manager.async_update_entry(entry, options=options)
            self.assertIsNone(self.registry.async_get(baseline.entity_id))
            current = self.registry.async_get(gap.entity_id)
            if mode == "direct":
                self.assertEqual(current.id, gap.id)
            else:
                self.assertIsNone(current)
            self.assertIsNotNone(self.registry.async_get(self.record.entity_id))

    async def test_downgrade_and_upgrade_keep_registry_id_name_and_disabled_choice(self):
        for version in (138, 139):
            self.hass.config_entries.async_update_entry(
                self.entry, data={**self.entry.data, "ecomain_firmware_version": version}
            )
            async_remove_unconfigured_registry_entries(self.hass, self.entry)
            current = self.registry.async_get(self.record.entity_id)
            self.assertIsNotNone(current)
            self.assertEqual(current.id, self.record.id)
            self.assertEqual(current.name, "My retained voltage")
            self.assertEqual(current.disabled_by, entity_registry.RegistryEntryDisabler.USER)
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, "measurement_types": ["power"]}
        )
        async_remove_unconfigured_registry_entries(self.hass, self.entry)
        self.assertIsNone(self.registry.async_get(self.record.entity_id))

    async def test_daily_solar_registry_choices_survive_capability_loss_until_explicit_deselection(self):
        self.hass.config_entries.async_update_entry(
            self.entry, options={"measurement_types": [], "ecomain_selected_slaves": [4],
                                 "solar_measurement_types": ["solar_today_actual_energy"]})
        registered = self.registry.async_get_or_create(
            "sensor", "enecess", f"ecomain:{SERIAL}:sub_4:key_solar_today_actual_energy:mode_local",
            config_entry=self.entry, suggested_object_id="my_existing_daily_solar")
        record = self.registry.async_update_entity(
            registered.entity_id, name="My retained daily solar",
            disabled_by=entity_registry.RegistryEntryDisabler.USER)
        for version in (139, None, 140):
            self.hass.config_entries.async_update_entry(
                self.entry, data={**self.entry.data, "ecomain_firmware_version": version})
            async_remove_unconfigured_registry_entries(self.hass, self.entry)
            current = self.registry.async_get(record.entity_id)
            self.assertIsNotNone(current)
            self.assertEqual((current.id, current.name, current.disabled_by),
                             (record.id, "My retained daily solar", entity_registry.RegistryEntryDisabler.USER))
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, "solar_measurement_types": []})
        async_remove_unconfigured_registry_entries(self.hass, self.entry)
        self.assertIsNone(self.registry.async_get(record.entity_id))

    async def test_mixed_aggregate_stays_on_master_when_solar_source_is_unsupported(self):
        self.hass.config_entries.async_update_entry(
            self.entry,
            data={**self.entry.data, "ecomain_firmware_version": 139},
            options={
                "measurement_types": ["power"],
                "ecomain_selected_slaves": [1, 4],
                "solar_measurement_types": ["solar_actual_power"],
                "extra_entities": [{
                    "key": "combined",
                    "operation": "sum",
                    "sources": ["sub1_ch1_power_rt", "solar_actual_power"],
                }],
            },
        )
        coordinator = EcoMainModbusCoordinator(
            self.hass, self.entry, None, build_entry_specs(self.entry.data, self.entry.options)
        )
        self.addAsyncCleanup(coordinator.async_shutdown)
        self.entry.runtime_data = SimpleNamespace(coordinator=coordinator)
        added = []
        await sensor_platform.async_setup_entry(self.hass, self.entry, added.extend)
        combined = next(entity for entity in added if entity.entity_description.key == "combined")
        self.assertEqual(combined.unique_id, f"ecomain:{SERIAL}:key_combined:mode_local")
        self.assertIn(combined.unique_id, build_entry_sensor_unique_ids(self.entry.data, self.entry.options))
        self.assertEqual(
            device_info_fields(combined.device_info)["identifiers"],
            {("enecess", f"ecomain:{SERIAL}:mode_local")},
        )

    async def test_offline_displayed_options_save_keeps_real_registry_and_selections(self):
        self.mocks["read_holding_registers"].side_effect = ConnectionError("offline fixture")
        flow = ConfigFlow.async_get_options_flow(self.entry)
        flow.hass = self.hass
        flow.handler = self.entry.entry_id
        flow.context = {}
        result = await flow.async_step_init()
        self.assertEqual(result["errors"], {"base": "cannot_connect_local"})
        result = await flow.async_step_init(
            result["data_schema"]({"extra_action": "measurement_types"})
        )
        self.assertEqual(result["data_schema"]({})["measurement_types"], ["power", "voltage"])
        result = await getattr(flow, "async_step_" + result["step_id"])(
            result["data_schema"]({"flow_action": "save"})
        )
        result = await flow.async_step_init(result["data_schema"]({"extra_action": "finish"}))
        self.assertEqual(result["data"]["measurement_types"], ["power", "voltage"])
        current = self.registry.async_get(self.record.entity_id)
        self.assertIsNotNone(current)
        self.assertEqual(current.id, self.record.id)
        self.assertEqual(current.name, "My retained voltage")
        self.assertEqual(current.disabled_by, entity_registry.RegistryEntryDisabler.USER)
