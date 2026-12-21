import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_PATTERNS = [
    ("orkiks", re.compile(r"\borkiks\b", re.IGNORECASE)),
    ("velly", re.compile(r"\bvelly\b", re.IGNORECASE)),
    ("quitly", re.compile(r"\bquitly\b", re.IGNORECASE)),
    ("osp", re.compile(r"\bosp\b", re.IGNORECASE)),
    ("okul yolu", re.compile(r"okul\s+yolu", re.IGNORECASE)),
    ("dev F/I", re.compile(r"\bdev\s+[FI]\b")),
    ("MA:/VE: ref", re.compile(r"\b(?:MA|VE):")),
    ("rfethaegeist", re.compile(r"rfethaegeist", re.IGNORECASE)),
    ("ilhanegeist", re.compile(r"ilhanegeist", re.IGNORECASE)),
    ("egeist", re.compile(r"egeist", re.IGNORECASE)),
    ("dev-home", re.compile(r"dev-home", re.IGNORECASE)),
    ("orkiks-readonly", re.compile(r"orkiks-readonly", re.IGNORECASE)),
    ("work email ferhat", re.compile(r"ferhat\.ersoy@", re.IGNORECASE)),
    ("work email ilhan", re.compile(r"ilhan_peker@", re.IGNORECASE)),
]

TEXT_SUFFIXES = {".md", ".py", ".toml", ".txt", ".json", ".patch", ".yml", ".yaml", ".ts"}
SKIP_DIRS = {".git", "__pycache__", "dist", "build", ".pytest_cache"}


def _iter_scanned_files():
    targets = [
        ROOT / "src",
        ROOT / "patches",
        ROOT / "skills.lock",
        ROOT / "README.md",
        ROOT / "llms.txt",
    ]
    for target in targets:
        if target.is_file():
            yield target
        elif target.is_dir():
            for p in sorted(target.rglob("*")):
                if not p.is_file():
                    continue
                if any(part in SKIP_DIRS for part in p.parts):
                    continue
                if p.suffix.lower() in TEXT_SUFFIXES or p.name in {"skills.lock", "llms.txt"}:
                    yield p


class SanitizationTest(unittest.TestCase):
    def test_no_company_references_in_public_repo(self):
        hits = []
        for path in _iter_scanned_files():
            text = path.read_text(encoding="utf-8", errors="replace")
            for lineno, line in enumerate(text.splitlines(), start=1):
                for label, pattern in FORBIDDEN_PATTERNS:
                    if pattern.search(line):
                        rel = path.relative_to(ROOT).as_posix()
                        hits.append(f"{rel}:{lineno}: [{label}] {line.strip()[:100]}")
        self.assertEqual(hits, [], "Forbidden company references found:\n" + "\n".join(hits))

    def test_pattern_docs_python_blocks_parse(self):
        tk_dir = ROOT / "src/stratum/assets/docs/tasarim-kaliplari"
        errors = []
        for md in sorted(tk_dir.glob("*.md")):
            block = None
            start = 0
            is_python = False
            for number, line in enumerate(md.read_text(encoding="utf-8").splitlines(), start=1):
                if line.lstrip().startswith("```"):
                    if block is None:
                        block, start = [], number
                        is_python = line.strip()[3:].strip() == "python"
                    else:
                        if is_python:
                            try:
                                ast.parse("\n".join(block))
                            except SyntaxError as exc:
                                errors.append(f"{md.name}:{start + (exc.lineno or 0)}: {exc.msg}")
                        block = None
                elif block is not None:
                    block.append(line)
        self.assertEqual(errors, [], "Python syntax errors in pattern docs:\n" + "\n".join(errors))


if __name__ == "__main__":
    unittest.main()
