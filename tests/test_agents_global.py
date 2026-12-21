import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from stratum import agents, core, fs


class GlobalAgentsTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home, True)
        core.materialize_core(self.home)
        core.ensure_personal(self.home)

    def tearDown(self):
        # Safely remove links before temp dir cleanup
        for sdir in (self.home / ".claude/skills", self.home / ".agents/skills"):
            if sdir.is_dir():
                for item in list(sdir.iterdir()):
                    if fs.is_link(item):
                        fs.remove_link(item)

    def test_wires_all_4_agents_preserving_personal_sections(self):
        claude_md = self.home / ".claude/CLAUDE.md"
        claude_md.parent.mkdir(parents=True)
        claude_md.write_text("# Personal\nDefault model: sonnet.\n", encoding="utf-8")

        # Real personal skill folder must stay untouched
        personal_skill = self.home / ".claude/skills/paper2code"
        personal_skill.mkdir(parents=True)
        (personal_skill / "SKILL.md").write_text("# paper2code\n", encoding="utf-8")

        oc_json = self.home / ".config/opencode/opencode.json"
        oc_json.parent.mkdir(parents=True)
        oc_json.write_text(json.dumps({"plugin": ["my-plugin@1.0.0"]}), encoding="utf-8")

        pi_md = self.home / ".pi/agent/AGENTS.md"
        pi_md.parent.mkdir(parents=True)
        pi_md.write_text("## 9. Ortam (pi)\nKeep this section.\n", encoding="utf-8")

        warnings = agents.wire_global_agents(self.home)
        self.assertEqual(warnings, [])

        # Claude
        c_text = claude_md.read_text(encoding="utf-8")
        self.assertIn("Default model: sonnet.", c_text)
        self.assertIn("@~/.stratum/core/AGENTS.md", c_text)
        self.assertIn("@~/.stratum/core/docs/kodlama-metodolojisi.md", c_text)
        self.assertIn("@~/.stratum/personal/rules.md", c_text)
        self.assertTrue(personal_skill.is_dir() and not fs.is_link(personal_skill))
        self.assertTrue(fs.is_link(self.home / ".claude/skills/brainstorming"))

        # Antigravity
        gem_md = (self.home / ".gemini/config/AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("@[stratum-core](", gem_md)
        self.assertIn("@[stratum-methodology](", gem_md)
        gem_skills = json.loads((self.home / ".gemini/config/skills.json").read_text(encoding="utf-8"))
        self.assertTrue(gem_skills["entries"])

        # OpenCode preserves plugin and adds absolute instructions
        oc = json.loads(oc_json.read_text(encoding="utf-8"))
        self.assertEqual(oc["plugin"], ["my-plugin@1.0.0"])
        self.assertEqual(len(oc["instructions"]), 3)
        self.assertTrue(all("\\" not in p for p in oc["instructions"]))

        # Pi inlines core + methodology and preserves harness section
        p_text = pi_md.read_text(encoding="utf-8")
        self.assertIn("## 9. Ortam (pi)", p_text)
        self.assertIn("Paylaşılan Bilgi Tabanı", p_text)
        self.assertIn("Belirsizlik Protokolü", p_text)

        # Idempotent second run
        warnings2 = agents.wire_global_agents(self.home)
        self.assertEqual(warnings2, [])

    def test_foreign_link_warns_unless_replace_links(self):
        foreign_target = Path(tempfile.mkdtemp()).resolve() / "brainstorming"
        foreign_target.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, foreign_target.parent, True)

        link = self.home / ".claude/skills/brainstorming"
        fs.make_dir_link(foreign_target, link)

        w1 = agents.wire_global_agents(self.home, replace_links=False)
        self.assertTrue(any("points elsewhere" in w for w in w1))
        self.assertTrue(fs.same_path(fs.link_target(link), foreign_target))

        w2 = agents.wire_global_agents(self.home, replace_links=True)
        self.assertFalse(any("points elsewhere" in w for w in w2))
        self.assertTrue(fs.same_path(fs.link_target(link), self.home / ".stratum/core/skills/brainstorming"))

    def test_personal_override_links_and_restores_on_removal(self):
        agents.wire_global_agents(self.home)
        override = self.home / ".stratum/personal/skills/brainstorming"
        override.mkdir(parents=True)
        (override / "SKILL.md").write_text("# custom\n", encoding="utf-8")

        agents.wire_global_agents(self.home)
        link = self.home / ".claude/skills/brainstorming"
        self.assertTrue(fs.same_path(fs.link_target(link), override))

        shutil.rmtree(override)
        agents.wire_global_agents(self.home)
        self.assertTrue(fs.same_path(fs.link_target(link), self.home / ".stratum/core/skills/brainstorming"))


if __name__ == "__main__":
    unittest.main()
