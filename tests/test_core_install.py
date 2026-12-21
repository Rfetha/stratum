import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from stratum import core, fs


class CoreInstallTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home, True)

    def test_materialize_core_copies_packaged_assets(self):
        cdir = core.materialize_core(self.home)
        self.assertTrue((cdir / "AGENTS.md").is_file())
        self.assertTrue((cdir / "docs/kodlama-metodolojisi.md").is_file())
        self.assertFalse(fs.is_link(cdir))

    def test_materialize_core_dev_mode_links_repo_assets(self):
        dev_repo = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, dev_repo, True)
        assets = dev_repo / "src/stratum/assets"
        assets.mkdir(parents=True)
        (assets / "AGENTS.md").write_text("# dev\n", encoding="utf-8")

        cdir = core.materialize_core(self.home, dev_source=dev_repo)
        self.assertTrue(fs.is_link(cdir))
        self.assertTrue(fs.same_path(fs.link_target(cdir), assets))
        # Clean link before rmtree cleanup
        fs.remove_link(cdir)

    def test_ensure_personal_never_overwrites_existing_rules(self):
        pdir = core.ensure_personal(self.home)
        rules = pdir / "rules.md"
        rules.write_text("# Personal Rules\nAlways explain tradeoffs.\n", encoding="utf-8")
        core.ensure_personal(self.home)
        self.assertIn("Always explain tradeoffs.", rules.read_text(encoding="utf-8"))

    def test_personal_skill_overrides_core_skill(self):
        core.materialize_core(self.home)
        pdir = core.ensure_personal(self.home)
        override = pdir / "skills/brainstorming"
        override.mkdir(parents=True)
        (override / "SKILL.md").write_text("# custom brainstorming\n", encoding="utf-8")

        resolved = core.resolve_skill_sources(self.home)
        self.assertEqual(resolved["brainstorming"][0], "personal")
        self.assertTrue(fs.same_path(resolved["brainstorming"][1], override))

    def test_adopt_personal_skill_moves_real_dir_and_refuses_links(self):
        core.ensure_personal(self.home)
        src = Path(tempfile.mkdtemp()).resolve() / "my-skill"
        src.mkdir(parents=True)
        (src / "SKILL.md").write_text("# my skill\n", encoding="utf-8")
        self.addCleanup(shutil.rmtree, src.parent, True)

        link = src.parent / "link-skill"
        fs.make_dir_link(src, link)
        with self.assertRaises(ValueError):
            core.adopt_personal_skill(self.home, link)
        fs.remove_link(link)

        name, dest = core.adopt_personal_skill(self.home, src)
        self.assertEqual(name, "my-skill")
        self.assertTrue((dest / "SKILL.md").is_file())
        self.assertFalse(src.exists())

    def test_setup_shared_home_links_personal_and_memory(self):
        shared = Path(tempfile.mkdtemp()).resolve() / "win_stratum"
        shared.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, shared.parent, True)

        warnings = core.setup_shared_home(self.home, shared)
        self.assertEqual(warnings, [])
        self.assertTrue(fs.is_link(self.home / ".stratum/personal"))
        self.assertTrue(fs.is_link(self.home / ".stratum/memory"))
        fs.remove_link(self.home / ".stratum/personal")
        fs.remove_link(self.home / ".stratum/memory")

    def test_setup_shared_home_refuses_non_empty_local_dir(self):
        shared = Path(tempfile.mkdtemp()).resolve() / "win_stratum"
        shared.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, shared.parent, True)

        local_mem = self.home / ".stratum/memory/projects/demo"
        local_mem.mkdir(parents=True)
        (local_mem / "MEMORY.md").write_text("keep\n", encoding="utf-8")

        warnings = core.setup_shared_home(self.home, shared)
        self.assertEqual(len(warnings), 1)
        self.assertFalse(fs.is_link(self.home / ".stratum/memory"))
        self.assertTrue((local_mem / "MEMORY.md").is_file())
        fs.remove_link(self.home / ".stratum/personal")


if __name__ == "__main__":
    unittest.main()
