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


def classify(vendor, pci, model, device):
    if vendor == "10de":
        return "dedicated"
    if vendor == "8086":
        if pci == "0000:00:02.0":
            return "integrated"
        if re.search(r"\b(DG1|DG2|BMG|Battlemage|Arc [AB]\d+)", model, re.I):
            return "dedicated"
    if vendor == "1002":
        if re.search(r"Navi\s*\d|Polaris|Radeon (RX|Pro W)|Vega (10|20)\s*\[Radeon (RX|Pro)", model, re.I):
            return "dedicated"
        if re.search(r"Renoir|Cezanne|Rembrandt|Phoenix|Raphael|Raven|Lucienne|Picasso|Mendocino|Strix|Granite Ridge|VanGogh|Barcelo|Hawk Point", model, re.I):
            return "integrated"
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
        cards.append(GPU(pci, ids, model, driver, classify(ids[:4], pci, model, path), node))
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
