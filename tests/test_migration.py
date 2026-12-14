import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from migrate import migrate


class MigrationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name)
        self.data, self.cfg = home / "d", home / "c"
        context = patch.dict("os.environ", XDG_CONFIG_HOME=str(self.cfg))
        context.start()
        self.addCleanup(context.stop)

    def test_import_preserves_png_and_never_overwrites(self):
        old = self.data / "sobercrosshair/assets/star.png"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"custom pixels")
        pref = self.cfg / "sobercrosshair/config.json"
        pref.parent.mkdir(parents=True)
        cfg = {"theme": "paper", "preset": "PNG", "image": str(old), "shortcut": "F8"}
        pref.write_text(json.dumps(cfg))
        migrate(self.data)
        new = self.data / "soberpro/assets/star.png"
        dest = self.cfg / "soberpro/config.json"
        self.assertEqual(json.loads(dest.read_bytes()), {**cfg, "image": str(new)})
        self.assertEqual(new.read_bytes(), old.read_bytes())
        self.assertEqual(json.loads(pref.read_bytes()), cfg)
        dest.write_text('{"preset":"Ring"}')
        new.write_bytes(b"new")
        migrate(self.data)
        self.assertEqual(new.read_bytes(), b"new")
        self.assertEqual(json.loads(dest.read_bytes()), {"preset": "Ring"})

    def test_migrate_database_and_backups(self):
        old = self.data / "sobersuite"
        (old / "backups").mkdir(parents=True)
        (old / "backups/sober-copy.json").write_text("{}")
        db = sqlite3.connect(old / "library.sqlite3")
        self.addCleanup(db.close)
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE visits(id INTEGER)")
        db.execute("INSERT INTO visits VALUES(42)")
        db.commit()
        migrate(self.data)
        db.execute("INSERT INTO visits VALUES(43)")
        db.commit()
        migrate(self.data)
        new = sqlite3.connect(self.data / "soberpro/library.sqlite3")
        self.addCleanup(new.close)
        self.assertEqual(new.execute("SELECT id FROM visits").fetchall(), [(42,)])
        self.assertEqual((self.data / "soberpro/backups/sober-copy.json").read_text(), "{}")
