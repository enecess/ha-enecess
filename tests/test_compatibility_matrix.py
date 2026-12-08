"""Release sampling follows the support policy rather than fixed old patches."""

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
        self.assertEqual(
            run_matrix.select_versions(
                [
                    "2025.8.9",
                    "2025.9.0",
                    "2025.9.7",
                    "2025.10.4",
                    "2025.12.0",
                    "2025.12.5",
                    "2026.1.3",
                    "2026.3.0",
                    "2026.3.4",
                    "2026.6.0",
                    "2026.6.4",
                    "2026.9.4",
                    "2026.11.0",
                    "2026.11.1",
                    "2026.11.2",
                    "2026.12.1",
                ]
            ),
            ["2025.9.0", "2025.12.5", "2026.3.4", "2026.6.4", "2026.9.4", "2026.11.1"],
        )

    def test_sampling_crosses_years_and_sorts_numeric_versions(self):
        self.assertEqual(
            run_matrix.select_versions(
                [
                    "2027.3.2",
                    "2026.3.9",
                    "2025.9.0",
                    "2026.3.10",
                    "2025.12.5",
                    "2026.11.1",
                ]
            ),
            ["2025.9.0", "2025.12.5", "2026.3.10", "2026.11.1"],
        )

    def test_quarterly_samples_and_endpoints_are_deduplicated(self):
        self.assertEqual(
            run_matrix.select_versions(
                [
                    "2025.9.0",
                    "2025.9.0",
                    "2025.12.5",
                    "2025.12.5",
                    "2026.11.1",
                    "2026.11.1",
                ]
            ),
            ["2025.9.0", "2025.12.5", "2026.11.1"],
        )

    def test_metadata_filters_prereleases_and_wholly_yanked_releases_before_install(
        self,
    ):
        releases = {
            version: [{"yanked": False}]
            for version in ("2025.9.0", "2025.12.4", "2025.12.5", "2026.1.2", "2026.11.1")
        }
        releases.update(
            {
                "2025.12.6": [{"yanked": True}],
                "2026.2.0b1": [{"yanked": False}],
                "2026.2.0rc1": [{"yanked": False}],
                "2026.2.0.dev0": [{"yanked": False}],
                "2026.2.0": [],
                "2026.13.0": [{"yanked": False}],
            }
        )
        # A partially yanked release still has an available distribution.
        releases["2025.12.5"].append({"yanked": True})
        metadata = json.dumps({"releases": releases}).encode()
        installs = []

        def command(command, **kwargs):
            if command[1:3] == ["pip", "install"]:
                installs.append(command)
                recorded = json.loads((work / "results/matrix.json").read_text())
                self.assertEqual(list(recorded), ["2025.9.0", "2025.12.5", "2026.11.1"])
            return SimpleNamespace(returncode=0)

        with tempfile.TemporaryDirectory(dir="/dev-tmp") as directory:
            work = Path(directory)
            with (
                patch(
                    "sys.argv", ["run_matrix.py", "--work-dir", directory, "--uv", "uv"]
                ),
                patch.object(
                    run_matrix.urllib.request,
                    "urlopen",
                    side_effect=lambda url, **kwargs: io.BytesIO(
                        metadata if url.endswith("/json") else b"# constraints\n"
                    ),
                ),
                patch.object(run_matrix.subprocess, "run", side_effect=command),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(run_matrix.main(), 0)
            self.assertEqual(
                [
                    next(item for item in args if item.startswith("homeassistant=="))
                    for args in installs
                ],
                [
                    "homeassistant==2025.9.0",
                    "homeassistant==2025.12.5",
                    "homeassistant==2026.11.1",
                ],
            )

    def test_unavailable_required_endpoint_fails_before_install(self):
        for unavailable in ("2025.9.0", "2026.11.1"):
            with self.subTest(unavailable=unavailable):
                metadata = json.dumps(
                    {
                        "releases": {
                            version: [{"yanked": version == unavailable}]
                            for version in ("2025.9.0", "2026.11.1", "2026.11.2")
                        }
                    }
                ).encode()
                stderr = io.StringIO()
                with (
                    tempfile.TemporaryDirectory(dir="/dev-tmp") as directory,
                    patch(
                        "sys.argv", ["run_matrix.py", "--work-dir", directory, "--uv", "uv"]
                    ),
                    patch.object(
                        run_matrix.urllib.request,
                        "urlopen",
                        side_effect=lambda url, **kwargs: io.BytesIO(
                            metadata if url.endswith("/json") else b"# constraints\n"
                        ),
                    ),
                    patch.object(
                        run_matrix.subprocess,
                        "run",
                        return_value=SimpleNamespace(returncode=0),
                    ) as command,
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
