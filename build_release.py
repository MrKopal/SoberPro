"""Build a reproducible Linux tar and a matching installer from public files only."""

import argparse
import gzip
import hashlib
import io
from pathlib import Path
import tarfile

from soberpro import __version__

ROOT = Path(__file__).resolve().parent
NAME = f"SoberPro-{__version__}-Linux.tar"
FILES = """
.gitignore README.md RESEARCH.md VERIFICATION.md PUBLISH.md RECOVERY.md CHANGELOG.md SoberPro-2.0.png
docs/screenshots/editor.png docs/screenshots/overview.png docs/screenshots/quick.png docs/screenshots/servers.png
build_release.py install.py install.sh migrate.py uninstall.py
packaging/install-archive.sh.in packaging/soberpro.svg
tests/disconnect.py tests/f8.c tests/install.bats tests/live_roblox.py
tests/nested_smoke.py tests/run_nested.py tests/test_application.py
tests/test_gpu.py tests/test_friends.py tests/test_core.py tests/test_install.py tests/test_migration.py
tests/test_quick.py tests/test_servers.py tests/test_services.py tests/test_switching.py tests/test_theme.py
""".split()
MODULES = """
__init__ __main__ analytics application browser servers quick shortcuts control_pages database discovery
friends gpu launcher library library_pages overlay presence roblox settings sober
switching theme tracking ui visuals widgets workers x11
""".split()


def build(destination):
    destination.mkdir(parents=True, exist_ok=True)
    names = sorted(FILES + [f"soberpro/{name}.py" for name in MODULES])
    payload = io.BytesIO()
    with tarfile.open(fileobj=payload, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name in names:
            source = ROOT / name
            if source.resolve() != source or not source.is_file():
                raise ValueError(f"Missing file or symlink: {name}")
            content = source.read_bytes()
            info = tarfile.TarInfo(f"SoberPro/{name}")
            info.size = len(content)
            info.mode = 0o755 if name == "install.sh" else 0o644
            archive.addfile(info, io.BytesIO(content))
    raw = payload.getvalue()
    digest = hashlib.sha256(raw).hexdigest()
    template = (ROOT / "packaging/install-archive.sh.in").read_text()
    script = (
        template.replace("@ARCHIVE@", NAME).replace("@SHA256@", digest).replace("@SIZE@", str(len(raw)))
    )
    installer = "install-soberpro.sh"
    outputs = {NAME: raw, NAME + ".gz": gzip.compress(raw, mtime=0), installer: script.encode()}
    checksums = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in outputs.items()
    )
    outputs["SHA256SUMS"] = checksums.encode()
    for name in outputs:
        path = destination / name
        if path.is_symlink() or path.exists():
            raise FileExistsError(f"Choose an empty output directory with --output: {path}")
    for name, content in outputs.items():
        path = destination / name
        with path.open("xb") as stream:
            stream.write(content)
        path.chmod(0o755 if name == installer else 0o644)
    print(checksums, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    build(parser.parse_args().output)
