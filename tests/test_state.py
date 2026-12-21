import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from stratum import state


class StateTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home, True)

    def test_load_missing_returns_empty_state(self):
        s = state.load_state(self.home)
        self.assertEqual(s.schema_version, 1)
        self.assertIsNone(s.core)
        self.assertEqual(s.overlays, {})

    def test_save_and_load_round_trip(self):
        s = state.State(
            schema_version=1,
            core=state.CoreState(
                version="1.0.0",
                mode="packaged",
                dev_source=None,
                shared_home="/mnt/c/Users/demo/.stratum",
            ),
            overlays={
                "acme": state.OverlayRecord(
                    name="acme",
                    version="1.0.0",
                    source="github:acme/overlay",
                    ref="main",
                    commit="a" * 40,
                    core_pin="v1.0.0",
                    requires_core=">=1.0.0,<2.0.0",
                    dev=False,
                    workspaces=[r"C:\code\acme"],
                    attached_repos={
                        r"c:\code\acme\app": state.RepoAttachRecord(
                            path=r"C:\code\acme\app",
                            common_dir=r"C:\code\acme\app\.git",
                            managed_files=["CLAUDE.local.md"],
                            skill_mode="copy",
                        )
                    },
                )
            },
        )
        state.save_state(self.home, s)
        loaded = state.load_state(self.home)
        self.assertEqual(loaded, s)


if __name__ == "__main__":
    unittest.main()
