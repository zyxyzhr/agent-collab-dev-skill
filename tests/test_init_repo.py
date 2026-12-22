"""Run with python3 -m unittest discover -s tests -v. No network or packages required."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "agent-collab-dev"
SCRIPT = SKILL / "scripts" / "init_repo.py"
EXPECTED = {
    "README.md", "AGENTS.md", "PROGRESS.md", "HANDOFF.md",
    "docs/PRD.md", "docs/phase-01/PRD.md", "docs/ARCHITECTURE.md",
    "docs/DECISIONS.md", "docs/TASKS.md", ".github/pull_request_template.md",
}


class InitializationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "示例 project"
        self.repo.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/trunk")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Example", "-c", "user.email=test@example.invalid", *args],
            cwd=self.repo, text=True, encoding="utf-8", env=self.env
        ).strip()

    def invoke(self, *args, status=0, target=None):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(target or self.repo), *args],
            env=dict(self.env, PYTHONUTF8="1"), text=True, encoding="utf-8", capture_output=True,
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def snapshot(self):
        return {p.relative_to(self.repo).as_posix(): p.read_bytes()
                for p in self.repo.rglob("*")
                if ".git" not in p.relative_to(self.repo).parts and p.is_file()}

    def write(self, path, content):
        (self.repo / path).write_text(content, encoding="utf-8")

    def test_default_and_preview_do_not_write(self):
        for options in ([], ["--dry-run"]):
            self.assertEqual(self.invoke(*options).count("PLAN "), len(EXPECTED))
            self.assertEqual(self.snapshot(), {})
        self.assertIn("缺失", self.invoke("--check", status=1))
        self.assertEqual(self.snapshot(), {})

    def test_unborn_repo_and_internal_links(self):
        self.invoke("--apply", "--name", "示例项目", "--goal", "批量导出日志",
                    "--agent", "测试者", "--date", "2026-01-02")
        files = self.snapshot()
        self.assertEqual(set(files), EXPECTED)
        self.assertIn("示例项目", files["README.md"].decode())
        self.assertIn("批量导出日志", files["docs/PRD.md"].decode())
        handoff = files["HANDOFF.md"].decode()
        for value in ("trunk", "UNBORN", "测试者", "2026-01-02"):
            self.assertIn(value, handoff)
        for path, data in files.items():
            self.assertNotIn(b"{{", data)
            for link in re.findall(r"\]\(([^)]+)\)", data.decode()):
                destination = (self.repo / path).parent / link
                self.assertTrue(destination.is_file(), (path, link))
                self.assertTrue(destination.resolve().is_relative_to(self.repo.resolve()))
        self.invoke("--check")
        self.assertFalse(self.git("ls-files"))
        self.assertFalse(self.git("branch", "--list"))

    def test_repeated_apply_preserves_edits_and_other_files(self):
        self.write("LICENSE", "Existing license\n")
        self.write("README.md", "Hand-written text. See AGENTS.md.\n")
        self.git("add", "LICENSE", "README.md")
        self.git("commit", "-q", "-m", "Initial files")
        head = self.git("rev-parse", "HEAD")
        self.invoke("--apply")
        self.assertIn(head, (self.repo / "HANDOFF.md").read_text(encoding="utf-8"))
        self.assertEqual(self.snapshot()["LICENSE"], b"Existing license\n")
        self.assertTrue(self.snapshot()["README.md"].startswith(b"Hand-written"))
        self.write("PROGRESS.md", "Current milestone, do not reset.\n")
        before = self.snapshot()
        self.assertEqual(self.invoke("--apply", "--name", "新名").count("KEEP "), 10)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertFalse(self.git("diff", "--cached", "--name-only"))

    def test_legacy_instructions_are_kept_and_flagged(self):
        self.write("AGENTS.md", "Local instructions only")
        self.write("README.md", "Welcome")
        self.invoke("--apply")
        self.assertEqual(self.snapshot()["AGENTS.md"], b"Local instructions only")
        self.assertEqual(self.snapshot()["README.md"], b"Welcome")
        message = self.invoke("--check", status=1)
        for name in ("README.md", "PROGRESS.md", "HANDOFF.md", "docs/TASKS.md"):
            self.assertIn(name, message)

    def test_non_root_and_non_repository_are_rejected(self):
        nested = self.repo / "src"
        nested.mkdir()
        for path in (nested, self.repo.parent):
            self.invoke("--apply", status=2, target=path)
            self.assertFalse((path / "AGENTS.md").exists())

    def test_symlink_parent_and_leaf_are_rejected_before_writing(self):
        outside = self.repo.parent / "outside"
        outside.mkdir()
        for name, directory in (("docs", True), ("HANDOFF.md", False)):
            link = self.repo / name
            try:
                link.symlink_to(outside if directory else outside / "file",
                                target_is_directory=directory)
            except OSError as exc:
                self.skipTest(str(exc))
            self.invoke("--apply", status=2)
            self.assertFalse((self.repo / "README.md").exists())
            self.assertFalse(list(outside.iterdir()))
            link.unlink()

    def test_path_collision_is_detected_before_write(self):
        self.write("docs", "existing data")
        before = self.snapshot()
        self.invoke("--apply", status=2)
        self.assertEqual(self.snapshot(), before)

    def test_git_deletions_are_not_restored(self):
        self.write("AGENTS.md", "old")
        self.git("add", "AGENTS.md")
        self.git("commit", "-q", "-m", "Previous rules")
        (self.repo / "AGENTS.md").unlink()
        self.invoke("--apply", status=2)
        self.git("add", "-u")
        self.invoke("--apply", status=2)
        self.assertEqual(self.snapshot(), {})

    def test_ignored_destination_blocks_write(self):
        self.write(".gitignore", "docs/\n")
        self.invoke("--apply", status=2)
        self.assertEqual(self.snapshot(), {".gitignore": b"docs/\n"})

    def test_invalid_metadata_is_rejected_before_write(self):
        for args in (["--date", "2026-02-31"], ["--name", "bad\n# title"],
                     ["--goal", "{{PROJECT}}"], ["--agent", "  "]):
            self.invoke("--apply", *args, status=2)
        self.assertEqual(self.snapshot(), {})

    def test_task_record_requires_evidence_and_two_updates(self):
        self.invoke("--apply")
        ledger = "docs/TASKS.md"
        text = (self.repo / ledger).read_text(encoding="utf-8")
        text = text.replace("TODO | - | - | - | - |", "DONE | A | docs/first | UNBORN | - |")
        self.write(ledger, text)
        message = self.invoke("--check", status=1)
        for fragment in ("证据", "PROGRESS.md", "HANDOFF.md"):
            self.assertIn(fragment, message)
        self.write(ledger, text.replace("UNBORN | - |", "UNBORN | PR #1 |"))
        for path in ("HANDOFF.md", "PROGRESS.md"):
            with (self.repo / path).open("a", encoding="utf-8") as f:
                f.write("\n## 2026-01-02 · T-001 · A\n\n见 PR #1。\n")
        self.invoke("--check")

    def test_duplicate_invalid_and_unclaimed_tasks(self):
        self.invoke("--apply")
        ledger = "docs/TASKS.md"
        before = (self.repo / ledger).read_text(encoding="utf-8")
        row = next(line for line in before.splitlines() if line.startswith("| T-001"))
        for modified in (before + row, before.replace("| TODO |", "| INVALID |"),
                         before.replace("| TODO |", "| IN_PROGRESS |"),
                         before.replace("| - | TODO", "| T-999 | TODO")):
            self.write(ledger, modified)
            self.invoke("--check", status=1)


if __name__ == "__main__":
    unittest.main()
