import os
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("flatpak") and shutil.which("Xwayland") and os.getuid() != 0,
                     "Installer test requires a normal user and Flatpak/XWayland executables.")
class InstallationTests(unittest.TestCase):
    def run_script(self, name, env, *arguments):
        return subprocess.run([sys.executable, "-B", str(ROOT / name), *arguments],
                              env=env, capture_output=True, text=True, timeout=30)

    def test_roundtrip_idempotence_and_preservation(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            data = home / "data with spaces"
            env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_DATA_HOME=str(data), XDG_CURRENT_DESKTOP="labwc")
            result = self.run_script("install.py", env)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            binary = home / ".local/bin/sobercrosshair"
            self.assertTrue(os.access(binary, os.X_OK))
            suite = binary.with_name("soberpro")
            self.assertTrue(os.access(suite, os.X_OK))
            self.assertTrue((data / "soberpro/app/soberpro/gpu.py").is_file())
            for module in ("quick", "browser", "friends", "servers", "shortcuts"):
                self.assertTrue((data / f"soberpro/app/soberpro/{module}.py").is_file())
            result = subprocess.run([suite, "diagnose"], env=env, text=True, capture_output=True,
                                    timeout=10, check=True)
            self.assertEqual(json.loads(result.stdout)["application"], "2.1.3")
            if shutil.which("shellcheck"):
                subprocess.run(["shellcheck", binary, suite], check=True)
            desktop = data / "applications/soberpro.desktop"
            self.assertIn("StartupWMClass=soberpro\n", desktop.read_text())
            icon_name = desktop.read_text().split("Icon=")[1].splitlines()[0]
            icons = data / "icons/hicolor/scalable/apps"
            icon = icons / (icon_name + ".svg")
            self.assertEqual(icon.read_bytes(), (ROOT / "packaging/soberpro.svg").read_bytes())
            if shutil.which("desktop-file-validate"):
                result = subprocess.run(["desktop-file-validate", str(desktop)], capture_output=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            # Simulate the former manifest, plus a user-edited launcher and an unrelated icon.
            legacy = icons / "sobercrosshair.svg"
            legacy.write_bytes(b"old")
            custom = desktop.with_name("SoberCrosshair.desktop")
            custom.write_text("custom")
            other = icons / "other.svg"
            other.write_bytes(b"old")
            manifest = data / "soberpro/installation.json"
            doc = json.loads(manifest.read_bytes())
            obsolete = data / "soberpro/app/soberpro/obsolete.py"
            obsolete.write_bytes(b"old")
            modified = obsolete.with_name("edited.py")
            modified.write_bytes(b"edited")
            for path in (legacy, custom, other, obsolete, modified):
                doc["files"][str(path)] = hashlib.sha256(b"old").hexdigest()
            manifest.write_text(json.dumps(doc))
            result = self.run_script("install.py", env)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(legacy.exists())
            self.assertFalse(obsolete.exists())
            self.assertEqual(modified.read_bytes(), b'edited')
            self.assertEqual(custom.read_text(), "custom")
            self.assertTrue(other.exists())
            assets = data / "soberpro/assets"
            assets.mkdir()
            (assets / "user-file").write_text("keep")
            result = self.run_script("uninstall.py", env)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(binary.exists())
            self.assertFalse(suite.exists())
            self.assertFalse(desktop.exists())
            self.assertFalse(icon.exists())
            self.assertFalse((data / "soberpro/installation.json").exists())
            self.assertEqual((assets / "user-file").read_text(), "keep")

    def test_refuses_unrelated_launcher(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_DATA_HOME=str(home / "data"))
            binary = home / ".local/bin/sobercrosshair"
            binary.parent.mkdir(parents=True)
            binary.write_text("unrelated")
            result = self.run_script("install.py", env)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(binary.read_text(), "unrelated")


if __name__ == "__main__":
    unittest.main()
