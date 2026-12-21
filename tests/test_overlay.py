import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from stratum import fs, overlay, state


def init_git_repo(path: Path, tracked_files: dict[str, str] | None = None) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=path, check=True)
    files = tracked_files or {"README.md": "hello\n"}
    for rel, content in files.items():
        fp = path / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content, encoding="utf-8")
        subprocess.run(["git", "add", rel], cwd=path, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=path, check=True, capture_output=True)


def make_sample_overlay(path: Path, name: str = "acme") -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / "stratum-overlay.toml").write_text(
        f'[overlay]\nname = "{name}"\nversion = "1.0.0"\nrequires_core = ">=1.0.0,<2.0.0"\n'
        'core_repo = "Rfetha/stratum"\ncore_pin = "v1.0.0"\n\n'
        '[rules]\nfile = "AGENTS.md"\n\n'
        '[skills]\ndir = "skills"\n\n'
        '[mcp]\nfile = "mcp.json"\n\n'
        '[lsp]\nopencode = "opencode-lsp.json"\n',
        encoding="utf-8",
    )
    (path / "AGENTS.md").write_text("# ACME Rules\nUse board.\n", encoding="utf-8")
    sk = path / "skills/acme-board"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_text("# acme-board\n", encoding="utf-8")
    (path / "mcp.json").write_text(
        json.dumps(
            {
                "mcpServers": {
                    "docs": {"type": "http", "url": "https://example.com/mcp"},
                    "tool": {"command": "npx", "args": ["pkg@1.0.0"], "env": {"FOO": "bar"}},
                }
            }
        ),
        encoding="utf-8",
    )
    (path / "opencode-lsp.json").write_text(
        json.dumps({"pyright": {"command": ["pyright-langserver", "--stdio"], "extensions": [".py"]}}),
        encoding="utf-8",
    )


class OverlayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.ws = self.tmp / "workspace"
        self.ws.mkdir()
        self.ov_src = self.ws / "acme-overlay"
        make_sample_overlay(self.ov_src)

    def test_check_semver_constraints(self):
        self.assertTrue(overlay.check_semver("1.0.0", ">=1.0.0,<2.0.0"))
        self.assertTrue(overlay.check_semver("v1.5.2", ">=1.0.0,<2.0.0"))
        self.assertFalse(overlay.check_semver("2.0.0", ">=1.0.0,<2.0.0"))
        self.assertFalse(overlay.check_semver("0.9.9", ">=1.0.0"))

    def test_attach_keeps_git_clean_and_respects_tracked_and_foreign_json(self):
        app = self.ws / "app"
        init_git_repo(app, {"CLAUDE.md": "repo claude\n", ".mcp.json": '{"mcpServers": {}}\n'})
        # Also create an untracked foreign .pi/mcp.json
        foreign_pi = app / ".pi/mcp.json"
        foreign_pi.parent.mkdir(parents=True)
        foreign_pi.write_text('{"custom": true}\n', encoding="utf-8")

        rec, warnings = overlay.add_overlay(self.home, f"local:{self.ov_src}", self.ws)
        self.assertIn(fs.norm_key(app), rec.attached_repos)
        self.assertTrue(any(".mcp.json" in w and "tracked" in w for w in warnings))
        self.assertTrue(any(".pi/mcp.json" in w and "not managed" in w for w in warnings))

        # Tracked .mcp.json and foreign .pi/mcp.json untouched
        self.assertEqual((app / ".mcp.json").read_text(encoding="utf-8"), '{"mcpServers": {}}\n')
        self.assertEqual(foreign_pi.read_text(encoding="utf-8"), '{"custom": true}\n')

        # Overlay files created & excluded; git status clean except our pre-existing foreign file
        self.assertTrue((app / "CLAUDE.local.md").is_file())
        self.assertTrue((app / "AGENTS.md").is_file())
        self.assertIn("Use board.", (app / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertTrue((app / "opencode.json").is_file())
        oc = json.loads((app / "opencode.json").read_text(encoding="utf-8"))
        self.assertEqual(oc["mcp"]["tool"]["command"], ["npx", "pkg@1.0.0"])
        self.assertEqual(oc["mcp"]["tool"]["environment"], {"FOO": "bar"})
        self.assertEqual(oc["mcp"]["docs"]["type"], "remote")
        self.assertTrue((app / ".agents/skills/acme-board/SKILL.md").is_file())
        st = subprocess.run(["git", "-C", str(app), "status", "--porcelain", "-uall"], capture_output=True, text=True).stdout
        self.assertEqual(st.strip(), "?? .pi/mcp.json")

        # Detach restores repo cleanly and keeps foreign file
        overlay.remove_overlay(self.home, "acme")
        self.assertFalse((app / "CLAUDE.local.md").exists())
        self.assertFalse((app / "opencode.json").exists())
        self.assertTrue(foreign_pi.is_file())
        exclude_text = (app / ".git/info/exclude").read_text(encoding="utf-8")
        self.assertNotIn("stratum:acme", exclude_text)

    def test_onedrive_workspace_uses_copy_mode_for_skills(self):
        od_ws = self.tmp / "OneDrive" / "work"
        app = od_ws / "svc"
        init_git_repo(app)
        rec, _ = overlay.add_overlay(self.home, f"local:{self.ov_src}", od_ws)
        rrec = rec.attached_repos[fs.norm_key(app)]
        self.assertEqual(rrec.skill_mode, "copy")
        self.assertFalse(fs.is_link(app / ".claude/skills/acme-board"))
        self.assertTrue((app / ".claude/skills/acme-board/SKILL.md").is_file())
        overlay.remove_overlay(self.home, "acme")
        self.assertFalse((app / ".claude/skills/acme-board").exists())

    def test_worktree_shares_exclude_block_until_last_detached(self):
        main_repo = self.ws / "main-repo"
        init_git_repo(main_repo)
        wt_path = self.ws / ".worktrees/main-repo/feat"
        wt_path.parent.mkdir(parents=True)
        subprocess.run(
            ["git", "-C", str(main_repo), "worktree", "add", "-b", "feat", str(wt_path)],
            check=True,
            capture_output=True,
        )

        rec, _ = overlay.add_overlay(self.home, f"local:{self.ov_src}", self.ws)
        self.assertIn(fs.norm_key(main_repo), rec.attached_repos)
        self.assertIn(fs.norm_key(wt_path), rec.attached_repos)

        # Detach only worktree; main repo still shares common info/exclude
        s = state.load_state(self.home)
        wt_key = fs.norm_key(wt_path)
        wt_rec = s.overlays["acme"].attached_repos[wt_key]
        overlay.detach_overlay_from_repo(wt_rec, "acme", s, exclude_key=wt_key)
        exclude_text = (main_repo / ".git/info/exclude").read_text(encoding="utf-8")
        self.assertIn("# stratum:acme:begin", exclude_text)

        # Remove full overlay -> exclude block finally removed
        overlay.remove_overlay(self.home, "acme")
        exclude_after = (main_repo / ".git/info/exclude").read_text(encoding="utf-8")
        self.assertNotIn("stratum:acme", exclude_after)


if __name__ == "__main__":
    unittest.main()
