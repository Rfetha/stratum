import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from stratum import fs, memory


def init_repo_with_origin(path: Path, remote_url: str | None = None) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=path, check=True, capture_output=True)
    if remote_url:
        subprocess.run(["git", "remote", "add", "origin", remote_url], cwd=path, check=True)


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / "home"
        self.home.mkdir()

    def tearDown(self):
        cproj = self.home / ".claude/projects"
        if cproj.is_dir():
            for d in cproj.iterdir():
                mem = d / "memory"
                if fs.is_link(mem):
                    fs.remove_link(mem)

    def test_normalize_remote_variants(self):
        self.assertEqual(memory.normalize_remote("git@github.com:Alice/MyApp.git"), "alice--myapp")
        self.assertEqual(memory.normalize_remote("https://github.com/Alice/MyApp.git"), "alice--myapp")
        self.assertEqual(memory.normalize_remote("https://gitlab.example.com/team/svc.git"), "gitlab-example-com--team--svc")

    def test_slug_stays_stable_when_origin_added_later(self):
        proj = self.tmp / "new-project"
        init_repo_with_origin(proj, remote_url=None)
        p1 = memory.get_memory_path(self.home, proj, init=True)
        subprocess.run(["git", "-C", str(proj), "remote", "add", "origin", "https://github.com/alice/new-project.git"], check=True)
        p2 = memory.get_memory_path(self.home, proj, init=True)
        self.assertEqual(p1, p2)
        idx = memory.load_index(self.home)
        self.assertIn("https://github.com/alice/new-project.git", idx["projects"][p1.name]["remotes"])

    def test_list_sorted_by_recent_and_search_finds_hits(self):
        old_p = self.tmp / "old"
        new_p = self.tmp / "new"
        old_p.mkdir()
        new_p.mkdir()
        d_old = memory.get_memory_path(self.home, old_p, init=True)
        d_new = memory.get_memory_path(self.home, new_p, init=True)
        f_old = d_old / "note.md"
        f_new = d_new / "note.md"
        f_old.write_text("qdrant zero vectors bug\n", encoding="utf-8")
        f_new.write_text("terraform backend setup\n", encoding="utf-8")
        past = time.time() - 3600
        os.utime(f_old, (past, past))
        os.utime(d_old / "MEMORY.md", (past, past))

        listed = [s.slug for s in memory.list_memories(self.home)]
        self.assertEqual(listed[0], d_new.name)
        hits = memory.search_memories(self.home, "QDRANT")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].slug, d_old.name)

    def test_migrate_claude_recovers_turkish_cwd_skips_temp_and_preserves_sibling(self):
        # Project with Turkish characters & origin remote
        real_proj = self.tmp / "yüksek-tez"
        init_repo_with_origin(real_proj, "https://github.com/demo/yuksek-tez.git")
        c_dir = self.home / ".claude/projects/C--demo-y-ksek-tez"
        (c_dir / "memory").mkdir(parents=True)
        (c_dir / "memory/MEMORY.md").write_text("# Main memory\n", encoding="utf-8")
        (c_dir / "MEMORY.md").write_text("# Top-level sibling\n", encoding="utf-8")
        (c_dir / "session.jsonl").write_text(
            json.dumps({"type": "user", "cwd": str(real_proj)}) + "\n",
            encoding="utf-8",
        )

        # Temp directory should be skipped (even without session.jsonl)
        temp_dir = self.home / ".claude/projects/C--Users-x-AppData-Local-Temp-tmp123"
        (temp_dir / "memory").mkdir(parents=True)
        (temp_dir / "memory/MEMORY.md").write_text("scratch\n", encoding="utf-8")

        # Only treat `temp_dir` as temp here since pytest/unittest temp root itself sits in Temp/.
        orig_is_temp = memory._is_temp_or_system_dir
        with unittest.mock.patch.object(
            memory,
            "_is_temp_or_system_dir",
            side_effect=lambda s: "tmp123" in s.lower() or (str(self.tmp).lower() not in s.lower() and orig_is_temp(s)),
        ):
            dry = memory.migrate_claude_memories(self.home, dry_run=True)
            self.assertEqual(dry.conflict_count, 0)
            self.assertFalse(fs.is_link(c_dir / "memory"))
            planned = [a for a in dry.actions if a.status == "planned"]
            self.assertEqual(len(planned), 1)
            self.assertEqual(planned[0].slug, "demo--yuksek-tez")
            self.assertTrue(planned[0].has_sibling_memory)

            rep = memory.migrate_claude_memories(self.home, dry_run=False, keep_backup=True)
            self.assertEqual(rep.errors, [])
            self.assertTrue(fs.is_link(c_dir / "memory"))
            canon = self.home / ".stratum/memory/projects/demo--yuksek-tez"
            self.assertTrue((canon / "MEMORY.md").is_file())
            self.assertTrue((canon / "MEMORY.top-level.md").is_file())
            self.assertTrue(any(p.name.startswith("memory.bak-") for p in c_dir.iterdir()))
            self.assertFalse(fs.is_link(temp_dir / "memory"))

        # Also verify raw dashed Claude key IS detected as temp by real helper
        self.assertTrue(orig_is_temp("C--Users-x-AppData-Local-Temp-tmp123"))
        self.assertFalse(orig_is_temp(r"C:\Users\demo\code\my-app"))


if __name__ == "__main__":
    unittest.main()
