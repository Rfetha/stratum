import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from stratum import backup, core, memory, state


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home, True)

    def test_create_backup_zips_personal_memory_and_state(self):
        core.ensure_personal(self.home)
        (core.personal_dir(self.home) / "rules.md").write_text("custom rule\n", encoding="utf-8")
        proj = self.home / "proj"
        proj.mkdir()
        mem = memory.get_memory_path(self.home, proj, init=True)
        (mem / "fact.md").write_text("important fact\n", encoding="utf-8")
        state.save_state(self.home, state.State())

        archive = backup.create_backup(self.home)
        self.assertTrue(archive.is_file())
        with zipfile.ZipFile(archive) as zf:
            names = set(zf.namelist())
        self.assertIn("state.json", names)
        self.assertIn("personal/rules.md", names)
        self.assertIn("memory/index.json", names)
        self.assertTrue(any(n.endswith("fact.md") for n in names))


if __name__ == "__main__":
    unittest.main()
