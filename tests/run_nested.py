"""Launch a disposable labwc-on-Wayland smoke test without changing the session."""

import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labwc", default="labwc")
    parser.add_argument("--library-path", default="")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--stress", type=int, default=0)
    args = parser.parse_args()
    if args.stress and not os.getenv("TEST_F8"):
        parser.error("Set TEST_F8 to the compiled tests/f8.c helper (see VERIFICATION.md)")
    if not os.environ.get("WAYLAND_DISPLAY"):
        parser.error("A Wayland host session is required.")
    with tempfile.TemporaryDirectory(prefix="soberpro-labwc-") as tmp:
        directory = Path(tmp)
        config = directory / "config"
        config.mkdir()
        (config / "rc.xml").write_text("<labwc_config><core><xwaylandPersistence>yes"
                                      "</xwaylandPersistence></core></labwc_config>\n")
        (config / "autostart").write_text("# Isolated test session; no desktop autostart.\n")
        result = directory / "result.json"
        env = dict(os.environ, WLR_BACKENDS="headless" if args.headless else "wayland",
                   WLR_WL_OUTPUTS="1", WLR_HEADLESS_OUTPUTS="1",
                   SOBER_STRESS=str(args.stress),
                   SOBER_HOST_WL=os.environ["WAYLAND_DISPLAY"],
                   SOBERPRO_NESTED_TEST="1",
                   SOBERPRO_HOST_DISPLAY=os.environ.get("DISPLAY", ""),
                   SOBERPRO_TEST_RESULT=str(result),
                   XDG_CONFIG_HOME=str(directory / "xdg-config"),
                   XDG_STATE_HOME=str(directory / "state"),
                   XDG_DATA_HOME=str(directory / "data"))
        if args.library_path:
            env["LD_LIBRARY_PATH"] = args.library_path
        command = shlex.join([sys.executable, "-B", str(Path(__file__).with_name("nested_smoke.py"))])
        with (directory / "labwc.log").open("w+") as log:
            child = subprocess.Popen([args.labwc, "-C", str(config), "-s", command],
                                     env=env, stdout=log, stderr=log)
            try:
                deadline = time.monotonic() + 55 + args.stress
                while not result.exists() and child.poll() is None and time.monotonic() < deadline:
                    time.sleep(.2)
                child.wait(timeout=.5)
            except subprocess.TimeoutExpired:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            log.seek(0)
            print(log.read()[-1500:])
        if not result.exists():
            print("Smoke test did not produce a result.")
            return 1
        output = json.loads(result.read_text())
        print(json.dumps(output, indent=2))
        return 0 if output.get("success") else 1


if __name__ == "__main__":
    sys.exit(main())
