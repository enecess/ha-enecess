"""Solar metadata, child identity and availability with real HA entities."""

from datetime import timedelta
import logging
from types import SimpleNamespace

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.helpers import device_registry, entity_registry
from homeassistant.helpers.entity_platform import EntityPlatform

from custom_components.enecess.ecomain import sensor as sensor_platform
from custom_components.enecess.ecomain.access.local.coordinator import (
    EcoMainModbusCoordinator,
)
from custom_components.enecess.ecomain.extras.sensor import EcoMainExtraSensor
from custom_components.enecess.ecomain.selection import (
    build_entry_descriptions,
    build_entry_specs,
    eligible_calibration,
)
from custom_components.enecess.ecomain.sensor import EcoMainSensor
from custom_components.enecess.ecomain.solar.calibration import Calibration
from custom_components.enecess.ecomain.solar.runtime import SolarCalibrationRuntime
from custom_components.enecess.runtime import EnecessRuntimeData
import test_runtime as runtime_fixture


class SolarClient:
    """Return synthetic local measurements with a controllable solar status."""

    def __init__(self):
        self.online = 1
        self.calls = []
        self.power_w = {4006: 10, 4008: -1}
        self.daily = {4018: 0xFF85, 4019: 123456, 4023: 234567,
                      4027: 876, 4028: 345678, 4032: 456789}

    async def async_set_target(self, host, port):
        pass

    async def read_holding_registers(self, address, count):
        self.calls.append((address, count))
        if address == 3009:
            return SimpleNamespace(registers=[140])
        if address == 3101:
            return SimpleNamespace(registers=[1, 0, 0, self.online])
        values = {
            1000: 10000,
            4000: 1000,
            4002: 0xFF9C,
            4004: 200,
            4005: 987,
            **{address + word: (value * 100 >> (word * 16)) & 0xFFFF
               for address, value in self.power_w.items() for word in range(2)},
            4013: 0x8000,
            4014: 1001,
            **{address + word: (value >> (word * 16)) & 0xFFFF
               for address, value in self.daily.items()
               for word in range(1 if address in (4018, 4027) else 4)},
        }
        return SimpleNamespace(
            registers=[values.get(i, 0) for i in range(address, address + count)]
        )


class SolarRuntimeTests(runtime_fixture.RealHARuntimeFixture):
    def solar_platform(self, entry):
        platform = EntityPlatform(
            hass=self.hass,
            logger=logging.getLogger(__name__),
            domain="sensor",
            platform_name="enecess",
            platform=None,
            scan_interval=timedelta(seconds=30),
            entity_namespace=None,
        )
        platform.config_entry = entry
        self.addAsyncCleanup(platform.async_reset)
        return platform

    async def test_calibration_entities_share_child_and_update_without_a_poll(self):
        entry = self.make_entry("local")
        manager = self.hass.config_entries
        sources = ["solar_actual_power", "solar_estimated_power"]
        manager.async_update_entry(
            entry,
            data={**entry.data, "ecomain_firmware_version": 140},
            options={
                "ecomain_selected_slaves": [4],
                "measurement_types": [],
                "solar_measurement_types": sources,
                "solar_calibration": {"mode": "auto"},
            },
        )
        client = SolarClient()
        client.power_w = {4006: 4000, 4008: 2200}
        coordinator = EcoMainModbusCoordinator(
            self.hass, entry, client, build_entry_specs(entry.data, entry.options)
        )
        self.addAsyncCleanup(coordinator.async_shutdown)
        await coordinator.async_refresh()
        calls_before_fit = client.calls.copy()
        self.assertEqual(calls_before_fit, [(3009, 1), (3101, 4), (4006, 4)])
        self.assertEqual(
            [desc.key for desc in build_entry_descriptions(entry.data, entry.options)],
            sources,
        )
        runtimes = {}
        by_mode = {}
        for mode in ("off", "direct", "auto", "manual"):
            manager.async_update_entry(
                entry, options={**entry.options, "solar_calibration": {"mode": mode}}
            )
            if mode in ("auto", "manual"):
                runtimes[mode] = SolarCalibrationRuntime(
                    self.hass, entry, eligible_calibration(entry.data, entry.options)
                )
                self.addAsyncCleanup(runtimes[mode].async_shutdown)
            entry.runtime_data = EnecessRuntimeData(coordinator, solar=runtimes.get(mode))
            added = []
            await sensor_platform.async_setup_entry(self.hass, entry, added.extend)
            by_mode[mode] = {entity.entity_description.key: entity for entity in added}
        self.assertEqual(
            {
                mode: tuple(key for key in sensors if key not in sources)
                for mode, sensors in by_mode.items()
            },
            {
                "off": (),
                "direct": ("solar_optimizable_power",),
                "auto": ("solar_optimizable_power", "solar_baseline_power"),
                "manual": ("solar_optimizable_power", "solar_baseline_power"),
            },
        )
        direct = by_mode["direct"]["solar_optimizable_power"]
        auto = by_mode["auto"]
        manual = by_mode["manual"]
        gap = auto["solar_optimizable_power"]
        baseline = auto["solar_baseline_power"]
        self.assertEqual(
            manual["solar_baseline_power"].unique_id, auto["solar_baseline_power"].unique_id
        )
        self.assertEqual(manual["solar_optimizable_power"].unique_id, gap.unique_id)
        self.assertEqual(direct.unique_id, gap.unique_id)
        self.assertEqual(direct.native_value, 1800)
        platform = self.solar_platform(entry)
        await platform.async_add_entities(list(auto.values()))
        registry = entity_registry.async_get(self.hass)
        child_id = registry.async_get(auto["solar_actual_power"].entity_id).device_id
        self.assertIsNotNone(child_id)
        states = self.hass.states
        for key in ("solar_optimizable_power", "solar_baseline_power"):
            entity = auto[key]
            self.assertEqual(
                entity.unique_id,
                f"ecomain:{runtime_fixture.SERIAL}:sub_4:key_{key}:mode_local",
            )
            self.assertEqual(registry.async_get(entity.entity_id).device_id, child_id)
            self.assertEqual(entity.name, key)
            self.assertEqual(entity.native_unit_of_measurement, "W")
            self.assertEqual(entity.device_class, SensorDeviceClass.POWER)
            self.assertEqual(entity.state_class, SensorStateClass.MEASUREMENT)
            self.assertEqual(states.get(entity.entity_id).state, STATE_UNAVAILABLE)

        runtime = runtimes["auto"]
        for slope, expected in ((0.9, (1300, 3500)), (0.95, (1500, 3700))):
            runtime._publish(Calibration(slope, -100))
            self.assertEqual(
                tuple(float(states.get(e.entity_id).state) for e in (gap, baseline)),
                expected,
            )
        self.assertEqual(client.calls, calls_before_fit)
        self.assertEqual(
            coordinator.data, {"solar_estimated_power": 4000, "solar_actual_power": 2200}
        )
        for source in sources:
            coordinator.async_set_updated_data({source: 4000})
            self.assertFalse(direct.available)
            self.assertFalse(gap.available)
            self.assertFalse(baseline.available)

        runtime._publish(Calibration(0.9, -100))
        client.online = 0
        await coordinator.async_refresh()
        self.assertEqual(states.get(gap.entity_id).state, STATE_UNAVAILABLE)
        self.assertEqual(states.get(baseline.entity_id).state, STATE_UNAVAILABLE)
        client.online = 1
        for actual in (-20, 0):
            client.power_w[4008] = actual
            await coordinator.async_refresh()
            self.assertEqual(auto["solar_actual_power"].native_value, actual)
            self.assertEqual(direct.native_value, 4000)
            self.assertEqual(float(states.get(gap.entity_id).state), 3500)
            self.assertEqual(float(states.get(baseline.entity_id).state), 3500)
        runtime._publish(None)
        self.assertEqual(states.get(gap.entity_id).state, STATE_UNAVAILABLE)
        self.assertEqual(states.get(baseline.entity_id).state, STATE_UNAVAILABLE)

        await platform.async_reset()
        await platform.async_add_entities(list(manual.values()))
        for key in ("solar_optimizable_power", "solar_baseline_power"):
            entity = manual[key]
            self.assertEqual(entity.entity_id, auto[key].entity_id)
            self.assertEqual(registry.async_get(entity.entity_id).device_id, child_id)
            self.assertEqual(entity.name, key)
            self.assertEqual(entity.native_unit_of_measurement, "W")
            self.assertEqual(entity.device_class, SensorDeviceClass.POWER)
            self.assertEqual(entity.state_class, SensorStateClass.MEASUREMENT)
            self.assertEqual(states.get(entity.entity_id).state, STATE_UNAVAILABLE)

    async def test_solar_only_platform_creates_real_master_parent_and_preserves_custom_names(
        self,
    ):
        entry = self.make_entry("local")
        self.hass.config_entries.async_update_entry(
            entry,
            data={
                **entry.data,
                "ecomain_firmware_version": 140,
                "ecomain_selected_slaves": [4],
            },
            options={
                "measurement_types": [],
                "solar_measurement_types": ["solar_actual_power", "solar_today_actual_energy"],
                "extra_entities": [
                    {
                        "key": "extra_fictional_solar",
                        "name": "Fictional positive solar",
                        "operation": "absolute",
                        "sources": ["solar_actual_power"],
                    }
                ],
            },
        )
        coordinator = EcoMainModbusCoordinator(
            self.hass,
            entry,
            SolarClient(),
            build_entry_specs(entry.data, entry.options),
        )
        self.addAsyncCleanup(coordinator.async_shutdown)
        await coordinator.async_refresh()
        entry.runtime_data = SimpleNamespace(coordinator=coordinator)
        entities = []
        await sensor_platform.async_setup_entry(self.hass, entry, entities.extend)
        self.assertEqual(len(entities), 3)
        platform = self.solar_platform(entry)
        await platform.async_add_entities(entities)
        self.assertEqual(entities[0].name, "solar_actual_power")
        self.assertIsNone(entities[0].entity_description.translation_key)
        registry = device_registry.async_get(self.hass)
        registered = device_registry.async_entries_for_config_entry(
            registry, entry.entry_id
        )
        parent = next(
            (
                device
                for device in registered
                if ("enecess", f"ecomain:{runtime_fixture.SERIAL}:mode_local")
                in device.identifiers
            ),
            None,
        )
        self.assertIsNotNone(
            parent, "Solar-only setup must create the actual ecoMain registry parent"
        )
        child = next(
            (
                device
                for device in registered
                if ("enecess", f"ecomain:{runtime_fixture.SERIAL}:sub_4:mode_local")
                in device.identifiers
            ),
            None,
        )
        self.assertIsNotNone(child)
        self.assertEqual(child.via_device_id, parent.id)
        self.assertEqual(parent.model, "ecoMain")
        self.assertEqual(
            {
                entity_registry.async_get(self.hass)
                .async_get(entity.entity_id)
                .device_id
                for entity in entities
            },
            {child.id},
        )
        registry.async_update_device(parent.id, name_by_user="Fictional master name")
        daily_entity_id = entities[1].entity_id
        self.assertEqual(entities[1].name, "solar_today_actual_energy")
        self.assertEqual(entities[1].unique_id,
                         f"ecomain:{runtime_fixture.SERIAL}:sub_4:key_solar_today_actual_energy:mode_local")
        entity_registry.async_get(self.hass).async_update_entity(
            daily_entity_id, name="Fictional daily solar name")
        entity_id = entities[0].entity_id
        entity_registry.async_get(self.hass).async_update_entity(
            entity_id, name="Fictional solar name"
        )
        await platform.async_reset()
        entities = []
        await sensor_platform.async_setup_entry(self.hass, entry, entities.extend)
        await platform.async_add_entities(entities)
        self.assertEqual(entities[0].entity_id, entity_id)
        self.assertEqual(entities[1].entity_id, daily_entity_id)
        self.assertEqual(entity_registry.async_get(self.hass).async_get(daily_entity_id).name,
                         "Fictional daily solar name")
        self.assertEqual(
            registry.async_get(parent.id).name_by_user, "Fictional master name"
        )
        self.assertEqual(
            entity_registry.async_get(self.hass).async_get(entity_id).name,
            "Fictional solar name",
        )

    async def test_metadata_device_ownership_and_offline_recovery_keep_identity(self):
        entry = self.make_entry("local")
        data = {
            **entry.data,
            "ecomain_firmware_version": 140,
            "ecomain_selected_slaves": [1, 4],
        }
        options = {
            "measurement_types": ["power"],
            "solar_measurement_types": [
                "solar_irradiance",
                "solar_tilt_angle",
                "solar_module_temperature",
                "solar_actual_power",
                "solar_estimated_power",
                "solar_performance_ratio",
                "solar_actual_energy",
                "solar_estimated_energy",
                "solar_yesterday_performance_ratio",
                "solar_yesterday_estimated_energy",
                "solar_yesterday_actual_energy",
                "solar_today_performance_ratio",
                "solar_today_estimated_energy",
                "solar_today_actual_energy",
            ],
        }
        descriptions = {
            desc.key: desc for desc in build_entry_descriptions(data, options)
        }
        self.assertEqual({key for key in descriptions if key.startswith("solar_")},
                         set(options["solar_measurement_types"]))
        for key, unit, device_class, state_class, precision in (
            ("solar_yesterday_performance_ratio", "%", None, None, 1),
            ("solar_yesterday_estimated_energy", "Wh", SensorDeviceClass.ENERGY, None, 3),
            ("solar_yesterday_actual_energy", "Wh", SensorDeviceClass.ENERGY, None, 3),
            ("solar_today_performance_ratio", "%", None, None, 1),
            ("solar_today_estimated_energy", "Wh", SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, 3),
            ("solar_today_actual_energy", "Wh", SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, 3),
        ):
            with self.subTest(key=key):
                desc = descriptions[key]
                self.assertEqual((desc.native_unit_of_measurement, desc.device_class,
                                  desc.state_class, desc.suggested_display_precision),
                                 (unit, device_class, state_class, precision))
                self.assertEqual(desc.name, key)
                self.assertIsNone(desc.translation_key)
        self.assertEqual(
            descriptions["solar_irradiance"].device_class, SensorDeviceClass.IRRADIANCE
        )
        self.assertEqual(
            descriptions["solar_module_temperature"].device_class,
            SensorDeviceClass.TEMPERATURE,
        )
        self.assertEqual(
            descriptions["solar_actual_energy"].state_class,
            SensorStateClass.TOTAL_INCREASING,
        )
        self.assertIsNone(descriptions["solar_performance_ratio"].device_class)
        self.assertEqual(
            descriptions["solar_tilt_angle"].native_unit_of_measurement, "°"
        )
        self.assertEqual(
            descriptions["solar_tilt_angle"].state_class, SensorStateClass.MEASUREMENT
        )
        self.assertIsNone(descriptions["solar_actual_power"].translation_key)
        self.assertEqual(descriptions["solar_actual_power"].name, "solar_actual_power")
        client = SolarClient()
        coordinator = EcoMainModbusCoordinator(
            self.hass, entry, client, build_entry_specs(data, options)
        )
        self.addAsyncCleanup(coordinator.async_shutdown)
        sensor = EcoMainSensor(
            coordinator,
            "local",
            runtime_fixture.SERIAL,
            descriptions["solar_actual_power"],
        )
        derived = EcoMainExtraSensor(
            coordinator,
            "local",
            runtime_fixture.SERIAL,
            {
                "key": "extra_solar_abs",
                "name": "Fictional positive output",
                "operation": "absolute",
                "sources": ["solar_actual_power"],
            },
            descriptions["solar_actual_power"],
            4,
        )
        for entity in (sensor, derived):
            fields = runtime_fixture.device_info_fields(entity.device_info)
            self.assertEqual(fields["model"], "ecoSolarMonitor")
            self.assertEqual(
                fields["name"],
                f"ecoSolarMonitor {runtime_fixture.SERIAL} (Local)",
            )
            self.assertEqual(
                fields["via_device"],
                ("enecess", f"ecomain:{runtime_fixture.SERIAL}:mode_local"),
            )
        identity = sensor.unique_id
        self.assertEqual(
            identity,
            f"ecomain:{runtime_fixture.SERIAL}:sub_4:key_solar_actual_power:mode_local",
        )
        await coordinator.async_refresh()
        for key, expected in {
            "solar_irradiance": 100,
            "solar_tilt_angle": 20,
            "solar_module_temperature": -10,
            "solar_actual_power": -1,
            "solar_estimated_power": 10,
            "solar_performance_ratio": 98.7,
            "solar_actual_energy": 1.001,
            "solar_estimated_energy": 9223372036854776.0,
            "solar_yesterday_performance_ratio": -12.3,
            "solar_yesterday_estimated_energy": 123.456,
            "solar_yesterday_actual_energy": 234.567,
            "solar_today_performance_ratio": 87.6,
            "solar_today_estimated_energy": 345.678,
            "solar_today_actual_energy": 456.789,
        }.items():
            with self.subTest(key=key):
                self.assertAlmostEqual(coordinator.data[key], expected)
        self.assertEqual([call for call in client.calls if call[0] >= 4000],
                         [(4000, 1), (4002, 1), (4004, 32)])
        daily_sensors = {key: EcoMainSensor(coordinator, "local", runtime_fixture.SERIAL, descriptions[key])
                         for key in ("solar_yesterday_estimated_energy", "solar_yesterday_actual_energy",
                                     "solar_today_estimated_energy", "solar_today_actual_energy")}
        for raw, expected in (
            ({4019: 123000, 4023: 235000, 4028: 0, 4032: 0}, (123, 235, 0, 0)),
            ({4019: 124000, 4023: 230000, 4028: 1100, 4032: 2200}, (124, 230, 1.1, 2.2)),
        ):
            client.daily.update(raw)
            await coordinator.async_refresh()
            self.assertEqual(tuple(entity.native_value for entity in daily_sensors.values()), expected)
        self.assertTrue(sensor.available)
        self.assertEqual(sensor.native_value, -1)
        self.assertTrue(derived.available)
        self.assertEqual(derived.native_value, 1)
        client.online = 0
        client.calls.clear()
        await coordinator.async_refresh()
        self.assertFalse(sensor.available)
        self.assertFalse(derived.available)
        self.assertTrue(all(not entity.available for entity in daily_sensors.values()))
        self.assertEqual(coordinator.data["main_l1_power_rt"], 100)
        self.assertTrue(all(address < 4000 for address, _ in client.calls))
        client.online = 1
        client.daily.update({4019: 125000, 4023: 229000, 4027: 0xFF9C, 4028: 3500, 4032: 4500})
        await coordinator.async_refresh()
        self.assertEqual(coordinator.data["solar_today_performance_ratio"], -10)
        self.assertTrue(all(entity.available for entity in daily_sensors.values()))
        self.assertEqual(tuple(entity.native_value for entity in daily_sensors.values()), (125, 229, 3.5, 4.5))
        self.assertTrue(sensor.available)
        self.assertEqual(sensor.unique_id, identity)
