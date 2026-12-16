"""Check the Home Assistant support window and constrained installs."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tests.compatibility import run_matrix


class CompatibilityMatrixTests(unittest.TestCase):
    def test_fixed_endpoints_and_newest_intervening_quarterly_patches(self):
        versions = [
            "2027.3.2",
            "2026.3.10",
            "2025.9.7",
            "2025.12.4",
            "2025.12.5",
            "2025.12.5",
            "2025.12.6",
            "2026.1.3",
            "2026.3.9",
            "2026.6.0",
            "2026.6.4",
            "2026.6.4",
            "2026.9.4",
            "2026.12.1",
            "2026.12.2",
            "2026.12.2",
            "2026.12.3",
        ]
        self.assertEqual(
            run_matrix.select_versions(versions),
            ["2025.12.5", "2026.3.10", "2026.6.4", "2026.9.4", "2026.12.2"],
        )
        hacs = json.loads((Path(__file__).parents[1] / "hacs.json").read_text())
        self.assertEqual(hacs["homeassistant"], run_matrix.MINIMUM_VERSION)

    def test_available_stable_releases_use_their_own_constraints(self):
        releases = {
            "2025.12.5": [{"yanked": False}],
            "2026.3.4": [{"yanked": True}, {"yanked": False}],
            "2026.3.5": [{"yanked": True}],
            "2026.6.4": [{"yanked": False}],
            "2026.6.5": [],
            "2026.9.4": [{"yanked": False}],
            "2026.9.5b1": [{"yanked": False}],
            "2026.9.5rc1": [{"yanked": False}],
            "2026.9.5.dev0": [{"yanked": False}],
            "2026.12.2": [{"yanked": False}],
        }
        metadata = json.dumps({"releases": releases}).encode()
        expected = {
            "2025.12.5": "3.13",
            "2026.3.4": "3.14",
            "2026.6.4": "3.14",
            "2026.9.4": "3.14",
            "2026.12.2": "3.14",
        }
        installs = []

        def run(command, **kwargs):
            if not installs:
                recorded = json.loads((work / "results/matrix.json").read_text())
                self.assertEqual(list(recorded.items()), list(expected.items()))
            if command[1:3] == ["pip", "install"]:
                version = next(
                    arg.removeprefix("homeassistant==")
                    for arg in command
                    if arg.startswith("homeassistant==")
                )
                installs.append(version)
                constraint = Path(command[command.index("--constraint") + 1])
                self.assertIn(
                    f"/{version}/homeassistant/package_constraints.txt",
                    constraint.read_text(),
                )
                self.assertEqual(
                    [arg for arg in command if arg.startswith(("pymodbus", "pycares"))],
                    ["pymodbus>=3.11.2"],
                )
            return SimpleNamespace(returncode=0)

        with (
            tempfile.TemporaryDirectory(dir="/dev-tmp") as directory,
            patch("sys.argv", ["run_matrix.py", "--work-dir", directory, "--uv", "uv"]),
            patch.object(
                run_matrix.urllib.request,
                "urlopen",
                side_effect=lambda url, **kwargs: io.BytesIO(
                    metadata if url.endswith("/json") else f"# {url}\n".encode()
                ),
            ),
            patch.object(run_matrix.subprocess, "run", side_effect=run),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            work = Path(directory)
            self.assertEqual(run_matrix.main(), 0)
            self.assertEqual(installs, list(expected))

    def test_unavailable_required_endpoint_fails_before_install(self):
        for unavailable in ("2025.12.5", "2026.12.2"):
            with self.subTest(unavailable=unavailable):
                releases = {
                    version: [{"yanked": version == unavailable}]
                    for version in ("2025.12.5", "2025.12.6", "2026.12.2", "2026.12.3")
                }
                metadata = json.dumps({"releases": releases}).encode()
                stderr = io.StringIO()
                with (
                    tempfile.TemporaryDirectory(dir="/dev-tmp") as directory,
                    patch(
                        "sys.argv", ["run_matrix.py", "--work-dir", directory, "--uv", "uv"]
                    ),
                    patch.object(
                        run_matrix.urllib.request,
                        "urlopen",
                        return_value=io.BytesIO(metadata),
                    ),
                    patch.object(run_matrix.subprocess, "run") as command,
                    contextlib.redirect_stderr(stderr),
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    with self.assertRaises(SystemExit) as failure:
                        run_matrix.main()
                    self.assertEqual(failure.exception.code, 2)
                    self.assertIn(f"HA {unavailable} is unavailable", stderr.getvalue())
                    self.assertFalse((Path(directory) / "results/matrix.json").exists())
                    command.assert_not_called()


if __name__ == "__main__":
    unittest.main()
