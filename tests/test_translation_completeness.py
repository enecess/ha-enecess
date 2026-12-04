"""Keep translation keys and format placeholders aligned with the source."""

import json
from pathlib import Path
import string
import unittest


ROOT = Path(__file__).resolve().parents[1] / "custom_components/enecess"


def flatten(value, prefix=""):
    result = {}
    for key, item in value.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(item, dict):
            result.update(flatten(item, path))
        else:
            result[path] = item
    return result


def placeholders(value):
    return {field for _, field, _, _ in string.Formatter().parse(value) if field}


class TranslationCompletenessTests(unittest.TestCase):
    def test_all_languages_match_source_keys_and_placeholders(self):
        source = flatten(json.loads((ROOT / "strings.json").read_text(encoding="utf-8")))
        paths = sorted((ROOT / "translations").glob("*.json"))
        self.assertIn("it.json", [path.name for path in paths])
        for path in paths:
            with self.subTest(language=path.stem):
                translated = flatten(json.loads(path.read_text(encoding="utf-8")))
                self.assertEqual(source.keys(), translated.keys())
                for key, value in translated.items():
                    with self.subTest(key=key):
                        self.assertIsInstance(value, str)
                        self.assertTrue(value.strip())
                        self.assertEqual(placeholders(source[key]), placeholders(value))

    def test_english_translation_matches_source(self):
        self.assertEqual(
            json.loads((ROOT / "strings.json").read_text(encoding="utf-8")),
            json.loads((ROOT / "translations/en.json").read_text(encoding="utf-8")),
        )

    def test_device_settings_share_local_title_and_polling_labels(self):
        for path in (ROOT / "strings.json", *sorted((ROOT / "translations").glob("*.json"))):
            with self.subTest(language=path.stem):
                resources = json.loads(path.read_text(encoding="utf-8"))
                setup = resources["config"]["step"]["ecomain_local_setup"]
                options = resources["options"]["step"]["init"]
                self.assertEqual(setup["title"], options["title"])
                for step in (setup, options):
                    sections = step.get("sections", {})
                    self.assertIn("modbus_polling", sections)
                    polling = sections["modbus_polling"]
                    self.assertTrue(polling["name"])
                    self.assertTrue(polling["data"]["local_update_interval"])
                    self.assertNotIn("local_update_interval", step["data"])
                    if path.stem == "zh-Hans":
                        self.assertEqual("设备设置", step["title"])
                        self.assertEqual("Modbus 轮询间隔", polling["name"])
                        self.assertEqual("秒数", polling["data"]["local_update_interval"])
                cloud = resources["options"]["step"]["ecomain_cloud_options"]
                self.assertNotEqual(options["title"], cloud["title"])
                self.assertNotIn("modbus_polling", cloud.get("sections", {}))
