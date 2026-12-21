import http.client
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from stratum import lock

SHA_A = "a" * 40
SHA_B = "b" * 40


def make_lock_text(entries, skills_dir: str | None = None) -> str:
    lines = []
    if skills_dir is not None:
        lines.append(f'skills_dir = "{skills_dir}"\n')
    for name, repo, ref, commit, path in entries:
        lines.append(
            f'[[skill]]\nname = "{name}"\nrepo = "{repo}"\nref = "{ref}"\n'
            f'commit = "{commit}"\npath = "{path}"\n'
        )
    return "\n".join(lines)


def fake_fetch(entry, scratch: Path) -> Path:
    d = scratch / f"fetched-{entry.name}"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_bytes(
        f"# {entry.name} @ {entry.commit[:7]}\nuse superpowers:writing-plans\n".encode()
    )
    return d


class LockTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.root, True)
        local = self.root / "src/stratum/assets/skills/local-one"
        local.mkdir(parents=True)
        (local / "SKILL.md").write_bytes(b"local skill\n")
        self.lock_path = self.root / "skills.lock"
        self.lock_path.write_text(
            make_lock_text(
                [
                    ("x", "obra/superpowers", "main", SHA_A, "skills/x"),
                    ("local-one", "local", "-", "-", "-"),
                ],
                skills_dir="src/stratum/assets/skills",
            ),
            encoding="utf-8",
        )

    def test_load_lock_defaults_skills_dir_and_validates(self):
        cfg = lock.load_lock(self.lock_path)
        self.assertEqual(cfg.skills_dir, "src/stratum/assets/skills")
        self.assertEqual(len(cfg.entries), 2)

        plain = self.root / "plain.lock"
        plain.write_text(make_lock_text([("x", "local", "-", "-", "-")]), encoding="utf-8")
        self.assertEqual(lock.load_lock(plain).skills_dir, "skills")

        dup = self.root / "dup.lock"
        dup.write_text(
            make_lock_text([("x", "local", "-", "-", "-"), ("x", "local", "-", "-", "-")]),
            encoding="utf-8",
        )
        with self.assertRaises(lock.SyncError):
            lock.load_lock(dup)

        bad_sha = self.root / "bad.lock"
        bad_sha.write_text(
            make_lock_text([("x", "obra/superpowers", "main", "short", "skills/x")]),
            encoding="utf-8",
        )
        with self.assertRaises(lock.SyncError):
            lock.load_lock(bad_sha)

    def test_load_lock_upstream_path_escaping_checkout_is_rejected(self):
        for bad in ("../outside", "skills/../../outside", "/abs/skills/x", "C:/abs/skills/x"):
            with self.subTest(path=bad):
                f = self.root / "escape.lock"
                f.write_text(
                    make_lock_text([("x", "obra/superpowers", "main", SHA_A, bad)]),
                    encoding="utf-8",
                )
                with self.assertRaises(lock.SyncError):
                    lock.load_lock(f)

    def test_http_truncated_download_raises_sync_error(self):
        with mock.patch("urllib.request.urlopen", side_effect=http.client.IncompleteRead(b"par", 10)):
            with self.assertRaises(lock.SyncError):
                lock._http("https://codeload.github.com/x/y/tar.gz/abc", {})

    def test_strip_prefixes_removes_namespace_keeps_prose(self):
        self.assertEqual(lock.strip_prefixes("use superpowers:writing-plans"), "use writing-plans")
        self.assertEqual(lock.strip_prefixes("see mattpocock-skills:pr"), "see pr")
        self.assertEqual(lock.strip_prefixes("You have superpowers."), "You have superpowers.")

    def test_build_single_tree_keeps_local_and_drops_unlisted(self):
        stale = self.root / "src/stratum/assets/skills/old"
        stale.mkdir(parents=True)
        (stale / "SKILL.md").write_bytes(b"gone\n")
        cfg = lock.load_lock(self.lock_path)
        lock.build(self.root, cfg, fake_fetch)

        x_md = (self.root / "src/stratum/assets/skills/x/SKILL.md").read_bytes()
        self.assertIn(b"use writing-plans", x_md)
        self.assertNotIn(b"superpowers:", x_md)
        self.assertEqual(
            (self.root / "src/stratum/assets/skills/local-one/SKILL.md").read_bytes(),
            b"local skill\n",
        )
        self.assertFalse(stale.exists())
        self.assertEqual(lock.check(self.root, cfg, fake_fetch), [])

    def test_build_applies_patch_with_lf(self):
        patch_dir = self.root / "patches"
        patch_dir.mkdir()
        (patch_dir / "x.patch").write_bytes(
            b"--- a/SKILL.md\n+++ b/SKILL.md\n@@ -1,2 +1,2 @@\n"
            b" # x @ aaaaaaa\n-use writing-plans\n+use patched-plan\n"
        )
        cfg = lock.load_lock(self.lock_path)
        lock.build(self.root, cfg, fake_fetch)
        content = (self.root / "src/stratum/assets/skills/x/SKILL.md").read_bytes()
        self.assertIn(b"use patched-plan", content)
        self.assertNotIn(b"\r\n", content)

    def test_update_advances_commit_and_dumps_skills_dir(self):
        changed = lock.update(
            self.root,
            self.lock_path,
            [],
            lambda repo, ref: SHA_B,
            fake_fetch,
        )
        self.assertEqual(len(changed), 1)
        self.assertEqual(changed[0][1], SHA_B)
        reloaded = lock.load_lock(self.lock_path)
        self.assertEqual(reloaded.skills_dir, "src/stratum/assets/skills")
        self.assertEqual(reloaded.entries[0].commit, SHA_B)

    def test_outdated_detects_changed_head(self):
        cfg = lock.load_lock(self.lock_path)
        out = lock.outdated(cfg.entries, lambda repo, ref: SHA_B)
        self.assertEqual([(e.name, sha) for e, sha in out], [("x", SHA_B)])


if __name__ == "__main__":
    unittest.main()
