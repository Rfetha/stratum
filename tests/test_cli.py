import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from stratum import cli, fs


class CliSmokeTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home, True)

    def tearDown(self):
        for sdir in (self.home / ".claude/skills", self.home / ".agents/skills"):
            if sdir.is_dir():
                for item in list(sdir.iterdir()):
                    if fs.is_link(item):
                        fs.remove_link(item)

    def _run(self, *argv: str) -> tuple[int, str]:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(list(argv), home=self.home)
        return code, buf.getvalue()

    def test_end_to_end_install_status_inspect_memory_backup_doctor(self):
        code, out = self._run("install")
        self.assertEqual(code, 0)
        self.assertIn("stratum v1.0.0 installed", out)

        code, out = self._run("status")
        self.assertEqual(code, 0)
        self.assertIn("28 core", out)

        code, out = self._run("skills", "list")
        self.assertEqual(code, 0)
        self.assertIn("brainstorming", out)
        self.assertIn("architecture-design", out)

        proj = self.home / "demo-app"
        proj.mkdir()
        code, mem_out = self._run("memory", "path", str(proj), "--init")
        self.assertEqual(code, 0)
        self.assertTrue(Path(mem_out.strip()).is_dir())

        code, out = self._run("inspect", str(proj))
        self.assertEqual(code, 0)
        self.assertIn("none (core only)", out)

        code, bak_out = self._run("backup")
        self.assertEqual(code, 0)
        self.assertTrue(Path(bak_out.strip()).is_file())

        code, out = self._run("doctor")
        self.assertEqual(code, 0)
        self.assertIn("doctor: clean", out)


if __name__ == "__main__":
    unittest.main()
