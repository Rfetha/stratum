import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from stratum import fs


class DirLinkTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_make_and_remove_link_preserves_target_files(self):
        target = self.tmp / "target_dir"
        target.mkdir()
        sentinel = target / "keep.txt"
        sentinel.write_text("important", encoding="utf-8")
        link = self.tmp / "link_dir"

        fs.make_dir_link(target, link)
        self.assertTrue(fs.is_link(link))
        self.assertTrue(fs.same_path(fs.link_target(link), target))
        self.assertEqual((link / "keep.txt").read_text(encoding="utf-8"), "important")

        fs.remove_link(link)
        self.assertFalse(fs.is_link(link))
        self.assertFalse(link.exists())
        self.assertTrue(sentinel.is_file())
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "important")

    def test_dangling_link_detected_by_is_link(self):
        target = self.tmp / "gone"
        target.mkdir()
        link = self.tmp / "dangling"
        fs.make_dir_link(target, link)
        target.rmdir()

        self.assertFalse(link.exists())
        self.assertTrue(fs.is_link(link))
        fs.remove_link(link)
        self.assertFalse(fs.is_link(link))

    def test_cycle_guard_rejects_self_parent_and_child(self):
        parent = self.tmp / "parent"
        child = parent / "child"
        child.mkdir(parents=True)

        with self.assertRaises(ValueError):
            fs.make_dir_link(parent, parent)
        with self.assertRaises(ValueError):
            fs.make_dir_link(parent, child)
        with self.assertRaises(ValueError):
            fs.make_dir_link(child, parent)

    def test_link_target_strips_extended_prefixes(self):
        with mock.patch("os.readlink", return_value=r"\\?\C:\Users\demo\target"):
            self.assertEqual(fs.link_target(Path("dummy")), Path(r"C:\Users\demo\target"))
        with mock.patch("os.readlink", return_value=r"\??\C:\Users\demo\target"):
            self.assertEqual(fs.link_target(Path("dummy")), Path(r"C:\Users\demo\target"))


class OneDriveTest(unittest.TestCase):
    def test_detects_onedrive_segment_case_insensitive(self):
        self.assertTrue(fs.is_onedrive_path(Path(r"C:\Users\demo\OneDrive\Desktop\repo")))
        self.assertTrue(fs.is_onedrive_path(Path("/mnt/c/Users/demo/onedrive/repo")))
        self.assertFalse(fs.is_onedrive_path(Path(r"C:\Users\demo\code\repo")))

    def test_detects_onedrive_env_prefix(self):
        base = Path(tempfile.gettempdir()) / "CorpDrive"
        with mock.patch.dict(os.environ, {"OneDriveCommercial": str(base)}, clear=False):
            self.assertTrue(fs.is_onedrive_path(base / "projects" / "app"))
            self.assertFalse(fs.is_onedrive_path(base.parent / "Other" / "app"))


class AtomicOpsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_atomic_replace_dir_swaps_content(self):
        target = self.tmp / "core"
        target.mkdir()
        (target / "old.txt").write_text("old", encoding="utf-8")
        rendered = self.tmp / "rendered"
        rendered.mkdir()
        (rendered / "new.txt").write_text("new", encoding="utf-8")

        fs.atomic_replace_dir(target, rendered)
        self.assertFalse((target / "old.txt").exists())
        self.assertEqual((target / "new.txt").read_text(encoding="utf-8"), "new")
        self.assertFalse(target.with_name(target.name + ".old").exists())

    def test_write_json_atomic_retries_transient_permission_error(self):
        dest = self.tmp / "data.json"
        real_replace = os.replace
        calls = {"n": 0}

        def flaky_replace(src, dst):
            calls["n"] += 1
            if calls["n"] < 3:
                raise PermissionError("busy")
            return real_replace(src, dst)

        with mock.patch("os.replace", side_effect=flaky_replace), mock.patch("time.sleep"):
            fs.write_json_atomic(dest, {"ok": True})

        self.assertEqual(calls["n"], 3)
        self.assertEqual(json.loads(dest.read_text(encoding="utf-8")), {"ok": True})


class ManagedBlockTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_upsert_preserves_personal_text_and_is_idempotent(self):
        md = self.tmp / "CLAUDE.md"
        md.write_text("# Personal\nUse sonnet.\n", encoding="utf-8")
        begin = "<!-- stratum:core:begin -->"
        end = "<!-- stratum:core:end -->"

        changed, outside = fs.upsert_managed_block(md, begin, end, "@~/.stratum/core/AGENTS.md")
        self.assertTrue(changed)
        self.assertIn("Use sonnet.", outside)
        content = md.read_text(encoding="utf-8")
        self.assertIn("Use sonnet.", content)
        self.assertIn(begin, content)
        self.assertIn(end, content)
        self.assertNotIn("\r\n", content)

        changed_again, _ = fs.upsert_managed_block(md, begin, end, "@~/.stratum/core/AGENTS.md")
        self.assertFalse(changed_again)

        removed = fs.remove_managed_block(md, begin, end)
        self.assertTrue(removed)
        self.assertEqual(md.read_text(encoding="utf-8"), "# Personal\nUse sonnet.\n")

    def test_remove_deletes_file_when_empty(self):
        md = self.tmp / "CLAUDE.local.md"
        begin = "<!-- stratum:orkiks:begin -->"
        end = "<!-- stratum:orkiks:end -->"
        fs.upsert_managed_block(md, begin, end, "overlay rules")
        self.assertTrue(fs.remove_managed_block(md, begin, end))
        self.assertFalse(md.exists())


class GitHelpersTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-b", "main"], cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.repo, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.repo, check=True)
        (self.repo / "README.md").write_text("hi\n", encoding="utf-8")
        subprocess.run(["git", "add", "README.md"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=self.repo, check=True, capture_output=True)

    def test_git_common_dir_and_tracked_check(self):
        common = fs.git_common_dir(self.repo)
        self.assertIsNotNone(common)
        self.assertTrue(fs.same_path(common, self.repo / ".git"))
        self.assertTrue(fs.git_is_tracked(self.repo, "README.md"))
        self.assertFalse(fs.git_is_tracked(self.repo, "CLAUDE.local.md"))

    def test_git_exclude_update_and_remove_keeps_other_lines(self):
        common = fs.git_common_dir(self.repo)
        exclude = common / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        exclude.write_text("# user rule\n.env.local\n", encoding="utf-8")

        fs.update_git_exclude(common, "acme", ["CLAUDE.local.md", ".agents/skills/demo"])
        text = exclude.read_text(encoding="utf-8")
        self.assertIn(".env.local", text)
        self.assertIn("# stratum:acme:begin", text)
        self.assertIn("CLAUDE.local.md", text)

        fs.remove_git_exclude(common, "acme")
        text_after = exclude.read_text(encoding="utf-8")
        self.assertIn(".env.local", text_after)
        self.assertNotIn("stratum:acme", text_after)


if __name__ == "__main__":
    unittest.main()
