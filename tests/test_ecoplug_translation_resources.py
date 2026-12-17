import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
TRANSLATION_FILES = (
    ROOT / "custom_components/enecess/strings.json",
    ROOT / "custom_components/enecess/translations/en.json",
    ROOT / "custom_components/enecess/translations/de.json",
    ROOT / "custom_components/enecess/translations/fr.json",
    ROOT / "custom_components/enecess/translations/it.json",
    ROOT / "custom_components/enecess/translations/pl.json",
    ROOT / "custom_components/enecess/translations/zh-Hans.json",
)


class EcoPlugTranslationResourceTests(unittest.TestCase):
    def test_ecoplug_selection_descriptions_exist_in_both_flows(self):
        for path in TRANSLATION_FILES:
            with self.subTest(path=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                config_description = data["config"]["step"]["ecoplug_select"]["description"]
                options_description = data["options"]["step"]["ecoplug_select"]["description"]
                self.assertTrue(config_description.strip())
                self.assertTrue(options_description.strip())

    def test_ecoplug_add_and_keep_prompts(self):
        for path in TRANSLATION_FILES:
            with self.subTest(path=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                setup = data["config"]["step"]["ecoplug_select"]
                options = data["options"]["step"]["ecoplug_select"]
                add_field = setup["data"]["ecoplug_selected"]
                keep_field = options["data"]["ecoplug_selected"]
                options_error = data["options"]["error"]["no_devices_selected"]
                self.assertNotEqual(add_field, keep_field)
                if path.stem in ("strings", "en"):
                    self.assertEqual(add_field, "Select Plugs to Add")
                    self.assertEqual(keep_field, "Select Plugs to Keep")
                    self.assertEqual(options_error, "Select at least one plug to keep.")
                    self.assertIn("active power and cumulative active energy", setup["description"])
                elif path.stem == "zh-Hans":
                    self.assertEqual(add_field, "选择要添加的插座")
                    self.assertEqual(keep_field, "选择要保留的插座")
                    self.assertEqual(options_error, "请至少选择一个要保留的插座。")
                    self.assertIn("有功功率和累计有功电能", setup["description"])

    def test_descriptions_do_not_expose_internal_entity_identifiers(self):
        for path in TRANSLATION_FILES:
            with self.subTest(path=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                description = data["config"]["step"]["ecoplug_select"]["description"]
                self.assertNotIn("power_rt", description)
                self.assertNotIn("energy_total", description)
                self.assertNotIn("unique_id", description)
