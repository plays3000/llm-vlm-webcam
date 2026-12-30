"""Distribution tests for vlm-agents-cli wheel artifacts."""

import unittest
from pathlib import Path
import tomllib
import zipfile
import tempfile
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = REPO_ROOT / "packages" / "vlm-agents-cli" / "pyproject.toml"
PACKAGE_DIR = REPO_ROOT / "packages" / "vlm-agents-cli" / "src" / "vlm_agents_cli"


class TestDistribution(unittest.TestCase):
    def test_pyproject_has_package_data(self):
        """pyproject.toml must declare theme.tcss as package data."""
        data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
        pkg_data = data.get("tool", {}).get("setuptools", {}).get("package-data", {})
        self.assertIn("vlm_agents_cli", pkg_data, "package-data for vlm_agents_cli missing")
        files = pkg_data["vlm_agents_cli"]
        self.assertIn("theme.tcss", files, "theme.tcss not listed in package-data")

    def test_theme_tcss_exists_in_source(self):
        """theme.tcss must exist in source tree."""
        theme_path = PACKAGE_DIR / "theme.tcss"
        self.assertTrue(theme_path.is_file(), f"theme.tcss not found at {theme_path}")

    def test_wheel_contains_theme_tcss(self):
        """Built wheel must include vlm_agents_cli/theme.tcss."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            result = subprocess.run(
                [
                    "uv",
                    "build",
                    "--wheel",
                    "--package",
                    "vlm-agents-cli",
                    "--out-dir",
                    str(out_dir),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, f"uv build failed: {result.stderr}")
            wheels = list(out_dir.glob("vlm_agents_cli-*.whl"))
            self.assertTrue(wheels, "No wheel produced")
            wheel_path = wheels[0]
            with zipfile.ZipFile(wheel_path) as z:
                names = z.namelist()
                self.assertIn("vlm_agents_cli/theme.tcss", names, "theme.tcss missing from wheel")
                data = z.read("vlm_agents_cli/theme.tcss")
                self.assertIn(b"Screen {", data, "theme.tcss content looks invalid")