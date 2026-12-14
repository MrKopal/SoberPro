"""Passive Linux graphics inventory and per-invocation Flatpak selection."""
from dataclasses import dataclass
from pathlib import Path
import re

PCI = r"[0-9a-f]{4}:[0-9a-f]{2}:[01][0-9a-f]\.[0-7]"
VENDORS = {"8086": "Intel", "1002": "AMD", "10de": "NVIDIA"}
MODES = {"auto": "Automatyczny", "system": "Domyślny systemu",
         "power": "Oszczędzanie energii", "manual": "Wybór ręczny"}


def read(path):
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def models():
    for path in ("/usr/share/hwdata/pci.ids", "/usr/share/misc/pci.ids", "/usr/share/pci.ids"):
        data = read(Path(path))
        if data:
            break
    result = {}
    vendor = ""
    for line in data.splitlines():
        if line and line[0] in "0123456789abcdef":
            vendor = line[:4]
        elif vendor in VENDORS and line.startswith("\t") and not line.startswith("\t\t"):
            result[vendor + ":" + line[1:5]] = line[5:].strip()
    return result


@dataclass(frozen=True)
class GPU:
    pci: str
    ids: str
    model: str
    driver: str
    kind: str
    node: str

    @property
    def key(self):
        return self.pci + "/" + self.ids

    @property
    def vendor(self):
        return VENDORS.get(self.ids[:4], self.ids[:4])

    @property
    def mechanism(self):
        if self.vendor == "NVIDIA" and self.driver == "nvidia":
            return "NVIDIA PRIME"
        if self.node and self.driver in {"amdgpu", "radeon", "i915", "xe", "nouveau"}:
            return "Mesa DRI_PRIME"
        return "brak potwierdzenia"


def classify(vendor, pci, model):
    if vendor == "10de":
        return "dedicated"
    if vendor == "8086":
        if pci == "0000:00:02.0":
            return "integrated"
        if re.search(r"\b(DG1|DG2|BMG|Battlemage|Arc [AB]\d+)", model, re.I):
            return "dedicated"
    if vendor == "1002":
        apus = (r"Renoir|Cezanne|Rembrandt|Phoenix|Raphael|Raven|Lucienne|Picasso|"
                r"Mendocino|Strix|Granite Ridge|VanGogh|Barcelo|Hawk Point")
        if re.search(apus, model, re.I):
            return "integrated"
        if re.search(r"Navi\s*\d|Polaris|Radeon (RX [0-9]|Pro W)|Vega (10|20)\s*\[Radeon (RX|Pro)", model, re.I):
            return "dedicated"
    return "unknown"


def detect(root=Path("/sys"), names=None):
    names = models() if names is None else names
    paths = {p.name: p for p in (root / "bus/pci/devices").glob("*")}
    for card in (root / "class/drm").glob("card[0-9]*"):
        if card.name[4:].isdigit():
            device = card / "device"
            paths.setdefault(read(device / "uevent").partition("PCI_SLOT_NAME=")[2].split("\n")[0], device)
    cards = []
    for pci, path in sorted(paths.items()):
        if not re.fullmatch(PCI, pci) or not read(path / "class").startswith("0x03"):
            continue
        ids = read(path / "vendor")[2:] + ":" + read(path / "device")[2:]
        if not re.fullmatch("[a-f0-9]{4}:[a-f0-9]{4}", ids):
            continue
        model = names.get(ids) or ids
        driver = (path / "driver").resolve().name if (path / "driver").is_symlink() else ""
        node = next((p.name for p in (path / "drm").glob("renderD*")
                     if p.name[7:].isdigit()), "")
        cards.append(GPU(pci, ids, model, driver, classify(ids[:4], pci, model), node))
    return cards


def power(root=Path("/sys/class/power_supply")):
    supplies = list(root.glob("*"))
    if any(read(p / "online") == "1" and read(p / "type") in ("Mains", "USB", "USB_C", "USB_PD")
           for p in supplies):
        return "zasilanie zewnętrzne"
    if any(read(p / "status") == "Discharging" for p in supplies):
        return "bateria"
    return "zasilanie nieznane"


@dataclass(frozen=True)
class Plan:
    status: str
    env: tuple = ()
    checks: tuple = ()

    def arguments(self, args):
        return [args[0], *("--env=" + item for item in self.env), *args[1:]]


def select(cards, mode, key, opengl, version=""):
    if mode == "system":
        return Plan("Wybór systemu")
    if mode == "manual":
        choices = [c for c in cards if c.key == key]
        if not choices:
            return Plan("Brak zapisanej karty · wybór systemu")
    else:
        kind = {"auto": "dedicated", "power": "integrated"}.get(mode)
        choices = [c for c in cards if c.kind == kind]
    if len(cards) < 2:
        return Plan("Wybór systemu · brak drugiej karty")
    for card in choices:
        status = f"{card.vendor} {card.pci} · {card.mechanism}"
        if card.mechanism == "NVIDIA PRIME":
            if sum(c.driver == "nvidia" for c in cards) != 1 or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", version):
                continue
            extra = "__GLX_VENDOR_LIBRARY_NAME=nvidia" if opengl else "__VK_LAYER_NV_optimus=NVIDIA_only"
            return Plan(status, ("__NV_PRIME_RENDER_OFFLOAD=1", extra),
                        ("nvidia", version.replace(".", "-"), "gl" if opengl else "vk"))
        if card.mechanism == "Mesa DRI_PRIME":
            if not opengl and card.driver == "radeon":
                continue
            address = card.pci.replace(":", "_").replace(".", "_")
            icd = {"amdgpu": "radeon", "nouveau": "nouveau"}.get(card.driver, "intel")
            return Plan(status, ("DRI_PRIME=pci-" + address + ("" if opengl else "!"),),
                        ("mesa", card.node, "gl" if opengl else icd))
    return Plan("Brak jednoznacznego obsługiwanego celu · wybór systemu")


def preference(settings, cards):
    from .sober import Control, parse_config

    if settings.gpu_mode == "system":
        return Plan("Wybór systemu")
    try:
        gl = parse_config(Control().file.read_bytes()).get("use_opengl", False)
    except FileNotFoundError:
        gl = False
    except (OSError, ValueError):
        gl = None
    if type(gl) is not bool:
        return Plan("Nieznany backend Sobera · wybór systemu")
    return select(cards, settings.gpu_mode, settings.gpu_id, gl,
                  read(Path("/sys/module/nvidia/version")))


# Only positional arguments derived from sysfs and fixed tokens. Never pass a URI.
PROBE = r"""
set -eu
base=/usr/lib/x86_64-linux-gnu/GL
if [ "$1" = mesa ]; then
    test -r "/dev/dri/$2" && test -w "/dev/dri/$2" || exit 1
    test "$DRI_PRIME" = "${4#*=}"
    if [ "$3" = gl ]; then
        test -e "$base/default/lib/libGLX_mesa.so.0"
    else
        test -r "$base/vulkan/implicit_layer.d/VkLayer_MESA_device_select.json"
        test -r "$base/vulkan/icd.d/${3}_icd.x86_64.json"
    fi
else
    test -r /dev/nvidiactl && test -w /dev/nvidiactl || exit 1
    found=0
    for device in /dev/nvidia[0-9]*; do
        if [ -c "$device" ] && [ -r "$device" ] && [ -w "$device" ]; then found=1; fi
    done
    test "$found" = 1
    test "$__NV_PRIME_RENDER_OFFLOAD" = 1
    grep -Fq "org.freedesktop.Platform.GL.nvidia-$2=" /.flatpak-info
    if [ "$3" = gl ]; then
        test "$__GLX_VENDOR_LIBRARY_NAME" = nvidia
        test -e "$base/nvidia-$2/lib/libGLX_nvidia.so.0"
    else
        test "$__VK_LAYER_NV_optimus" = NVIDIA_only
        test -r "$base/vulkan/icd.d/nvidia_icd.json"
        test -r "$base/vulkan/implicit_layer.d/nvidia_layers.json"
    fi
fi
echo GPU_OK
"""


def probe_arguments(plan, base):
    return plan.arguments([*base[:-1], "--command=sh", base[-1], "-c", PROBE, "gpu",
                           *plan.checks, *plan.env])


def evidence(proc, env):
    """Report only matching process environment and measured DRM render work."""
    delivered = False
    engines = set()
    try:
        entries = (proc / "environ").read_bytes().split(b"\0")
        delivered = bool(env) and all(item.encode() in entries for item in env)
    except OSError:
        pass
    for fd in (proc / "fdinfo").glob("[0-9]*"):
        fields = dict(line.split(":", 1) for line in read(fd).splitlines() if ":" in line)
        pci = fields.get("drm-pdev", "").strip()
        if re.fullmatch(PCI, pci) and any(
            re.fullmatch(r"drm-engine-(?:render|gfx|graphics|3D)\d*", key)
            and re.fullmatch(r"\s*[1-9]\d* ns", value)
            for key, value in fields.items()
        ):
            engines.add(pci)
    return delivered, sorted(engines)


def diagnostics(pid, env):
    # Manual refresh only. Inspect the sandbox child of the tracked wrapper.
    from .sober import query
    from .launcher import APP_ID, PS
    rows = [line.split("\t") for line in query(*PS).splitlines()]
    matching = [r[3] for r in rows if len(r) == 4 and r[0] == APP_ID and r[2] == str(pid)
                and r[3].isdecimal()]
    if len(matching) != 1:
        return "Proces Sobera niepotwierdzony"
    delivered, engines = evidence(Path("/proc") / matching[0], env)
    return ("Zmienne w procesie: " + ("potwierdzone" if delivered else "niepotwierdzone")
            + " · Aktywność renderowania DRM: " + (", ".join(engines) or "niepotwierdzona"))
