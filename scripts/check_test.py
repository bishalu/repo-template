"""Tests for scripts/check: the commit tier checks the staged index, and gitleaks runs at commit and at push.

    python3 -I scripts/check_test.py

Each test runs ./scripts/check directly in a throwaway repo built from this tree's tracked files, minus the stack
manifests (so only the stack-independent steps run) and this test, with this checkout's lintel and gitleaks linked in.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAKE_KEY = "AKIA" + "Z4OQPLM3XNVXY7HA"
NOQA = "# no" + "qa: F401"
LEFT_OUT = {"package.json", "package-lock.json", "pyproject.toml", "uv.lock", "scripts/check_test.py", ".lint-config"}


def run(cwd: Path, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PRE_COMMIT")) and k != "LINTEL_OWNER"}
    return subprocess.run(list(args), cwd=cwd, env={**clean, "UV_OFFLINE": "1", **env}, capture_output=True,
                          text=True, check=False)


def git(cwd: Path, *args: str) -> str:
    result = run(cwd, "git", *args)
    if result.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {result.stderr}")
    return result.stdout.strip()


class Gate(unittest.TestCase):
    base: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp())
        cls.base = cls.tmp / "base"
        cls.base.mkdir()
        for path in git(ROOT, "ls-files").splitlines():
            if path in LEFT_OUT or not (ROOT / path).is_file():
                continue
            (cls.base / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / path, cls.base / path)
        git(cls.base, "init", "-q", "-b", "main")
        git(cls.base, "add", "-A")
        git(cls.base, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "gate files")

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self) -> None:
        self.repo = Path(tempfile.mkdtemp(dir=self.tmp)) / "repo"
        git(self.tmp, "clone", "-q", str(self.base), str(self.repo))
        git(self.repo, "config", "user.email", "t@t")
        git(self.repo, "config", "user.name", "t")
        (self.repo / ".lint-config").symlink_to((ROOT / ".lint-config").resolve())
        with (self.repo / ".git" / "info" / "exclude").open("a") as exclude:
            exclude.write(".lint-config\n")
        common = Path(git(ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        if (common / "lintel-tools").is_dir():
            (self.repo / ".git" / "lintel-tools").symlink_to(common / "lintel-tools")
        for hook in ("pre-commit", "pre-push"):  # what `uvx pre-commit install` writes names pre-commit; not executable,
            (self.repo / ".git" / "hooks" / hook).write_text("# pre-commit stand-in\n")  # so git skips it here

    def write(self, path: str, text: str) -> None:
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_text(text)

    def check(self, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
        return run(self.repo, "./scripts/check", *args, **env)

    def assertFails(self, result: subprocess.CompletedProcess[str], *texts: str) -> None:
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        for text in texts:
            self.assertIn(text, result.stdout)

    def assertPasses(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("All checks passed.", result.stdout)

    def test_a_clean_tree_passes(self) -> None:
        self.assertPasses(self.check())

    def test_bad_staged_content_fails_though_the_working_tree_is_clean(self) -> None:
        self.write("app.py", f"import os  {NOQA}\n")
        git(self.repo, "add", "app.py")
        self.write("app.py", "x = 1\n")
        self.assertFails(self.check(), "app.py", "lacks `reason=")

    def test_clean_staged_content_passes_though_the_working_tree_is_bad(self) -> None:
        self.write("app.py", "x = 1\n")
        git(self.repo, "add", "app.py")
        self.write("app.py", f"import os  {NOQA}\n")
        self.write("untracked.py", f"import sys  {NOQA}\n")
        agents = (self.repo / "AGENTS.md").read_text()
        self.write("AGENTS.md", agents + "\n[gone](docs/no-such-file.md)\n")
        self.assertPasses(self.check())

    def test_a_staged_dead_doc_link_fails_though_the_working_tree_fixed_it(self) -> None:
        agents = (self.repo / "AGENTS.md").read_text()
        self.write("AGENTS.md", agents + "\n[gone](docs/no-such-file.md)\n")
        git(self.repo, "add", "AGENTS.md")
        self.write("AGENTS.md", agents)
        self.assertFails(self.check(), "no-such-file.md")

    def test_a_staged_secret_fails_and_is_not_printed(self) -> None:
        self.write("settings.env", f"AWS_ACCESS_KEY_ID={FAKE_KEY}\n")
        git(self.repo, "add", "settings.env")
        result = self.check()
        self.assertFails(result, "gitleaks found a secret in the staged changes", "settings.env")
        self.assertNotIn(FAKE_KEY, result.stdout + result.stderr)

    def test_a_secret_in_a_pushed_commit_fails_the_push(self) -> None:
        self.write("settings.env", f"AWS_ACCESS_KEY_ID={FAKE_KEY}\n")
        git(self.repo, "add", "settings.env")
        git(self.repo, "commit", "-q", "-m", "a commit the hooks never saw")
        head = git(self.repo, "rev-parse", "HEAD")
        result = self.check("--pre-push", PRE_COMMIT_FROM_REF="0" * 40, PRE_COMMIT_TO_REF=head)
        self.assertFails(result, "gitleaks found a secret in a pushed commit", "settings.env")
        self.assertNotIn(FAKE_KEY, result.stdout + result.stderr)


    def test_a_push_of_another_branch_in_pre_commits_all_files_mode_is_scanned(self) -> None:
        git(self.repo, "checkout", "-q", "-b", "other")
        self.write("settings.env", f"AWS_ACCESS_KEY_ID={FAKE_KEY}\n")
        git(self.repo, "add", "settings.env")
        git(self.repo, "commit", "-q", "-m", "a commit the hooks never saw")
        git(self.repo, "checkout", "-q", "main")
        result = self.check("--pre-push", PRE_COMMIT_LOCAL_BRANCH="refs/heads/other", PRE_COMMIT_REMOTE_NAME="origin")
        self.assertFails(result, "gitleaks found a secret in a pushed commit", "settings.env")
        self.assertNotIn(FAKE_KEY, result.stdout + result.stderr)


if __name__ == "__main__":
    sys.exit(0 if unittest.main(exit=False).result.wasSuccessful() else 1)
