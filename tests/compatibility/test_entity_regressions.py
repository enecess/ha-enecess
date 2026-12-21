"""Entity regressions using real HA coordinators and entity registries."""

import logging
from datetime import timedelta

from homeassistant.const import MAJOR_VERSION, MINOR_VERSION
from homeassistant.helpers import entity_registry
from homeassistant.helpers.entity_platform import EntityPlatform
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from custom_components.enecess.ecomain.extras.sensor import EcoMainExtraSensor
from custom_components.enecess.ecomain.meter.model import build_specs_cloud
from custom_components.enecess.ecomain.model import build_sensor_descriptions
from custom_components.enecess.ecomain.sensor import EcoMainSensor
import test_runtime as runtime_fixture


class RealHAEntityRegressionTests(runtime_fixture.RealHARuntimeFixture):
    async def test_existing_registry_identity_and_custom_names_survive(self):
        entry = self.make_entry("cloud")
        coordinator = DataUpdateCoordinator(
            self.hass,
            logging.getLogger(__name__),
            name="Fictional registry",
            config_entry=entry,
        )
        coordinator.async_set_updated_data({"main_all_power_avg_1m": 10.0})
        descriptions = build_sensor_descriptions(build_specs_cloud([]))
        power = EcoMainSensor(
            coordinator, "cloud", runtime_fixture.SERIAL, descriptions[0]
        )
        energy = EcoMainSensor(
            coordinator,
            "cloud",
            runtime_fixture.SERIAL,
            next(
                item
                for item in descriptions
                if item.key == "main_all_energy_accumulated"
            ),
        )
        formula = EcoMainExtraSensor(
            coordinator,
            "cloud",
            runtime_fixture.SERIAL,
            {
                "key": "extra_formula_fixture",
                "name": "My chosen formula",
                "operation": "formula",
                "sources": ["main_all_power_avg_1m"],
                "result_type": "power",
                "variables": {"x": "main_all_power_avg_1m"},
                "expression": "x * 2",
            },
            None,
            0,
        )
        entities = [power, energy, formula]
        expected_unique_ids = [
            "ecomain:FICTIONAL-COMPAT-MAIN-001:key_main_all_power_avg_1m:mode_cloud",
            "ecomain:FICTIONAL-COMPAT-MAIN-001:key_main_all_energy_accumulated:mode_cloud",
            "ecomain:FICTIONAL-COMPAT-MAIN-001:key_extra_formula_fixture:mode_cloud",
        ]
        registry = entity_registry.async_get(self.hass)
        existing_ids = []
        for index, unique_id in enumerate(expected_unique_ids):
            existing = registry.async_get_or_create(
                "sensor",
                "enecess",
                unique_id,
                config_entry=entry,
                suggested_object_id=f"existing_fixture_{index}",
                original_name=f"Legacy name {index}",
            )
            registry.async_update_entity(existing.entity_id, name=f"User name {index}")
            existing_ids.append(existing.entity_id)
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
        await platform.async_add_entities(entities)
        self.assertEqual([entity.unique_id for entity in entities], expected_unique_ids)
        self.assertEqual([entity.entity_id for entity in entities], existing_ids)
        self.assertTrue(all(entity.has_entity_name for entity in entities))
        self.assertEqual(formula.name, "My chosen formula")
        self.assertEqual(formula.native_value, 20.0)
        device_prefix = (
            "ecoMain FICTIONAL-COMPAT-MAIN-001 (Cloud) "
            if (MAJOR_VERSION, MINOR_VERSION) >= (2026, 11)
            else ""
        )
        for index, entity_id in enumerate(existing_ids):
            self.assertEqual(registry.async_get(entity_id).name, f"User name {index}")
            self.assertEqual(
                self.hass.states.get(entity_id).attributes["friendly_name"],
                f"{device_prefix}User name {index}",
            )
