import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from soberpro.gpu import GPU, classify, detect, select
from soberpro.settings import Settings, load, save

IG = GPU("0000:00:02.0", "8086:9bca", "UHD", "i915", "integrated", "renderD128")
NV = GPU("0000:01:00.0", "10de:1f91", "GTX", "nvidia", "dedicated", "")
AMD = GPU("0000:02:00.0", "1002:1234", "Navi", "amdgpu", "dedicated", "renderD129")


def plan(cards, mode="auto", key="", gl=False):
    return select(cards, mode, key, gl, "570.169")


class Inventory(unittest.TestCase):
    def test_sysfs_without_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "bus/pci/devices" / IG.pci
            (p / "drm/renderD128").mkdir(parents=True)
            (p / "driver").symlink_to(root / "i915")
            for name, value in (("class", "0x030000"), ("vendor", "0x8086"), ("device", "0x9bca")):
                (p / name).write_text(value)
            self.assertEqual(detect(root, {IG.ids: "UHD"}), [IG])
            (p / "class").unlink()
            self.assertEqual(detect(root), [])

    def test_single_and_missing(self):
        for cards in ([], [NV], [IG]):
            self.assertFalse(plan(cards).env)

    def test_nvidia(self):
        cards = [IG, NV]
        self.assertEqual(plan(cards).env, ("__NV_PRIME_RENDER_OFFLOAD=1", "__VK_LAYER_NV_optimus=NVIDIA_only"))
        self.assertEqual(plan(cards, gl=True).env[-1], "__GLX_VENDOR_LIBRARY_NAME=nvidia")
        self.assertFalse(select(cards, "auto", "", False).env)
        self.assertFalse(plan(cards, "system").env)
        self.assertEqual(plan(cards, "power").env, ("DRI_PRIME=pci-0000_00_02_0!",))

    def test_multiple(self):
        cards = [IG, NV, replace(NV, pci="0000:03:00.0")]
        self.assertFalse(plan(cards, "manual", NV.key).env)
        self.assertEqual(plan(cards + [AMD]).env, plan([IG, AMD]).env)
        self.assertFalse(plan([IG, replace(AMD, driver="vfio-pci")]).env)

    def test_mesa_hybrids(self):
        for vendor, model, expected in (("1002", "Phoenix", "integrated"), ("1002", "Navi 23", "dedicated"),
                                        ("8086", "DG2", "dedicated"), ("1002", "unknown", "unknown")):
            self.assertEqual(classify(vendor, AMD.pci, model), expected)
        for ig, dg in [(replace(IG, ids="1002:1235", driver="amdgpu"), AMD),
                       (IG, replace(AMD, ids="8086:1234", driver="xe"))]:
            self.assertEqual(plan([ig, dg]).env, ("DRI_PRIME=pci-0000_02_00_0!",))
            self.assertEqual(plan([ig, dg], "manual", dg.key, True).env, ("DRI_PRIME=pci-0000_02_00_0",))

    def test_upgrade_persistence_and_replacement(self):
        s = Settings.from_dict({"version": 2, "theme": "dark"})
        self.assertEqual(s.gpu_mode, "auto")
        s.gpu_mode, s.gpu_id = "manual", AMD.key
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings"
            save(s, path)
            self.assertEqual(load(path), s)
        self.assertFalse(plan([IG, replace(AMD, ids="1002:abcd")], "manual", s.gpu_id).env)
        self.assertEqual(Settings.from_dict({"gpu_id": "--env=X"}).gpu_id, "")
        self.assertEqual(Settings.from_dict({"gpu_mode": "bad"}).gpu_mode, "system")

    def test_usage_evidence(self):
        from soberpro.gpu import evidence
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            (proc / "fdinfo").mkdir()
            (proc / "environ").write_bytes(b"DRI_PRIME=x\0")
            fd = proc / "fdinfo/5"
            fd.write_text("drm-pdev: 0000:01:00.0\ndrm-engine-render: 0 ns")
            self.assertEqual(evidence(proc, ("DRI_PRIME=x",)), (True, []))
            fd.write_text("drm-pdev: 0000:01:00.0\ndrm-engine-render: 51 ns")
            self.assertEqual(evidence(proc, ("DRI_PRIME=y",)), (False, [NV.pci]))

    def test_rx_vega_apu_is_not_a_discrete_card(self):
        self.assertEqual(classify("1002", AMD.pci, "Raven [Radeon RX Vega 10]"), "integrated")
        self.assertEqual(classify("1002", AMD.pci, "Radeon RX Vega"), "unknown")

    def test_only_current_vulkan_device_record_is_reported(self):
        from soberpro.tracking import LogReader

        reader = LogReader()
        stamp = "Roblox: 2026-12-14T19:55:49.685Z,1,6 "
        record = "[FLog::Graphics] Vulkan Device: Vendor 10de Device 2882"
        reader.consume(stamp + record, since=2_000_000_000)
        reader.consume(record, since=1)
        reader.consume(stamp + "[FLog::Graphics] Vulkan Device: NVIDIA GeForce RTX 4060", 1)
        self.assertIsNone(reader.vulkan_id)
        reader.consume(stamp + record, since=1)
        self.assertEqual(reader.vulkan_id, "10de:2882")
        reader.consume(stamp + "[FLog::Graphics] Vulkan Device: Driver 620.292.256", 1)
        self.assertEqual(reader.vulkan_id, "10de:2882")
        with tempfile.TemporaryDirectory() as tmp:
            reader.poll(Path(tmp), 1)
            self.assertIsNone(reader.vulkan_id)
