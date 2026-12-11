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
ALLOW = "[extend]\nuseDefault = true\n[allowlist]\npaths = ['settings[.]env']\n"  # gitleaks: skip settings.env
LEFT_OUT = {"package.json", "package-lock.json", "pyproject.toml", "uv.lock", "scripts/check_test.py", ".lint-config"}


def run(cwd: Path, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PRE_COMMIT")) and k != "LINTEL_OWNER"}
    return subprocess.run(list(args), cwd=cwd, env={**clean, **env}, capture_output=True, text=True, check=False)


def pinned_gitleaks_on_path() -> str | None:
    found = shutil.which("gitleaks")
    if found and subprocess.run([found, "version"], capture_output=True, text=True, check=False).stdout.strip() == "8.30.1":
        return str(Path(found).resolve())
    return None


PATH_GITLEAKS = pinned_gitleaks_on_path()


def git(cwd: Path, *args: str) -> str:
    result = run(cwd, "git", *args)
    if result.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {result.stderr}")
    return result.stdout.strip()


class Repo(unittest.TestCase):
    """A throwaway clone of this tree's gate files, with lintel and gitleaks linked in."""

    base: Path
    left_out = LEFT_OUT

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp())
        cls.base = cls.tmp / "base"
        cls.base.mkdir()
        for path in git(ROOT, "ls-files").splitlines():
            if path in cls.left_out or not (ROOT / path).is_file():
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
        self.addCleanup(shutil.rmtree, self.repo.parent, True)  # each clone goes as soon as its test ends
        git(self.tmp, "clone", "-q", str(self.base), str(self.repo))
        git(self.repo, "config", "user.email", "t@t")
        git(self.repo, "config", "user.name", "t")
        (self.repo / ".lint-config").symlink_to((ROOT / ".lint-config").resolve())
        with (self.repo / ".git" / "info" / "exclude").open("a") as exclude:
            exclude.write(".lint-config\n")
        common = Path(git(ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        if (common / "lintel-tools").is_dir():
            (self.repo / ".git" / "lintel-tools").symlink_to(common / "lintel-tools")
        elif PATH_GITLEAKS:  # pinned gitleaks only on PATH: link it where the gate looks once a test hides PATH's copy
            (self.repo / ".git" / "lintel-tools" / "gitleaks-8.30.1").mkdir(parents=True)
            (self.repo / ".git" / "lintel-tools" / "gitleaks-8.30.1" / "gitleaks").symlink_to(PATH_GITLEAKS)
        for hook in ("pre-commit", "pre-push"):  # what `uvx pre-commit install` writes names pre-commit; not executable,
            (self.repo / ".git" / "hooks" / hook).write_text("# pre-commit stand-in\n")  # so git skips it here

    def write(self, path: str, text: str) -> None:
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_text(text)

    def check(self, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
        """The gate as git's pre-commit hook runs it (git names the index in GIT_INDEX_FILE), or as given."""
        hook = {} if args else {"GIT_INDEX_FILE": str(self.repo / ".git" / "index")}
        return run(self.repo, "./scripts/check", *args, **{**hook, **env})

    def assertFails(self, result: subprocess.CompletedProcess[str], *texts: str) -> None:
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        for text in texts:
            self.assertIn(text, result.stdout)

    def assertPasses(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("All checks passed.", result.stdout)



class Gate(Repo):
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


    def test_a_run_by_hand_needs_the_work_staged(self) -> None:
        self.write("app.py", "x = 1\n")
        self.assertFails(run(self.repo, "./scripts/check"), "Unstaged or untracked changes")
        git(self.repo, "add", "app.py")
        self.assertPasses(run(self.repo, "./scripts/check"))

    def test_a_secret_added_in_a_merge_commit_fails_the_push(self) -> None:
        git(self.repo, "checkout", "-q", "-b", "side")
        self.write("side.txt", "side\n")
        git(self.repo, "add", "side.txt")
        git(self.repo, "commit", "-q", "-m", "side")
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "merge", "-q", "--no-ff", "--no-commit", "side")
        self.write("settings.env", f"AWS_ACCESS_KEY_ID={FAKE_KEY}\n")
        git(self.repo, "add", "settings.env")
        git(self.repo, "commit", "-q", "-m", "a merge the hooks never saw")
        head = git(self.repo, "rev-parse", "HEAD")
        result = self.check("--pre-push", PRE_COMMIT_FROM_REF="0" * 40, PRE_COMMIT_TO_REF=head)
        self.assertFails(result, "gitleaks found a secret in a pushed commit", "settings.env")
        self.assertNotIn(FAKE_KEY, result.stdout + result.stderr)

    def test_gitleaks_settings_outside_the_judged_commit_cannot_allow_a_secret(self) -> None:
        self.write(".gitleaks.toml", ALLOW)
        self.write("permissive.toml", ALLOW)
        self.write("settings.env", f"AWS_ACCESS_KEY_ID={FAKE_KEY}\n")
        git(self.repo, "add", "settings.env")
        self.write(".gitleaksignore", "settings.env:aws-access-token:1\n")
        loose = {"GITLEAKS_CONFIG": str(self.repo / "permissive.toml"), "GITLEAKS_CONFIG_TOML": ALLOW}
        self.assertFails(self.check(**loose), "gitleaks found a secret in the staged changes", "settings.env")
        git(self.repo, "commit", "-q", "-m", "a commit the hooks never saw")
        head = git(self.repo, "rev-parse", "HEAD")
        result = self.check("--pre-push", PRE_COMMIT_FROM_REF="0" * 40, PRE_COMMIT_TO_REF=head, **loose)
        self.assertFails(result, "gitleaks found a secret in a pushed commit", "settings.env")
        self.assertNotIn(FAKE_KEY, result.stdout + result.stderr)

    def stage_secret(self) -> None:
        self.write("settings.env", f"AWS_ACCESS_KEY_ID={FAKE_KEY}\n")
        git(self.repo, "add", "settings.env")

    def push(self) -> subprocess.CompletedProcess[str]:
        return self.check("--pre-push", PRE_COMMIT_FROM_REF="0" * 40, PRE_COMMIT_TO_REF=git(self.repo, "rev-parse", "HEAD"))

    def test_git_settings_cannot_hide_a_secret_from_gitleaks(self) -> None:
        hiders = {  # each, alone, hides the secret from a plain `git log -p`, or from gitleaks
            "color": ({"color.ui": "always"}, {}),
            "no prefix": ({"diff.noprefix": "true"}, {}),
            "mnemonic prefix": ({"diff.mnemonicPrefix": "true"}, {}),
            "textconv": ({"diff.hide.textconv": "true"}, {".git/info/attributes": "*.env diff=hide\n"}),
            "external diff": ({"diff.external": "true"}, {}),
            "diff driver command": ({"diff.hide.command": "true"}, {".git/info/attributes": "*.env diff=hide\n"}),
            "binary attribute": ({}, {".git/info/attributes": "*.env -diff\n"}),
            "tracked binary attribute": ({}, {".gitattributes": "*.env -diff\n"}),
            "ignore file in .git": ({}, {".git/.gitleaksignore": "settings.env:aws-access-token:1\n"}),
        }
        for name, (config, files) in hiders.items():
            with self.subTest(name):
                self.setUp()
                for key, value in config.items():
                    git(self.repo, "config", key, value)
                for path, text in files.items():
                    self.write(path, text)
                if ".gitattributes" in files:
                    git(self.repo, "add", ".gitattributes")
                self.stage_secret()
                self.assertFails(self.check(), "gitleaks found a secret in the staged changes", "settings.env")
                git(self.repo, "commit", "-q", "-m", "a commit the hooks never saw")
                self.assertFails(self.push(), "gitleaks found a secret in a pushed commit", "settings.env")

    def test_a_replace_ref_cannot_hide_a_secret(self) -> None:
        self.stage_secret()
        secret = git(self.repo, "rev-parse", ":settings.env")
        (self.repo.parent / "clean.txt").write_text("nothing here\n")
        clean = git(self.repo, "hash-object", "-w", str(self.repo.parent / "clean.txt"))
        git(self.repo, "replace", secret, clean)
        self.assertFails(self.check(), "gitleaks found a secret in the staged changes", "settings.env")
        git(self.repo, "commit", "-q", "-m", "a commit the hooks never saw")
        self.assertFails(self.push(), "gitleaks found a secret in a pushed commit", "settings.env")

    def test_an_old_octopus_merge_does_not_fail_later_commits(self) -> None:
        for branch in ("b1", "b2"):
            git(self.repo, "checkout", "-q", "-b", branch, "main")
            self.write(f"{branch}.txt", f"{branch}\n")
            git(self.repo, "add", f"{branch}.txt")
            if branch == "b1":
                self.stage_secret()
            git(self.repo, "commit", "-q", "-m", branch)
        git(self.repo, "checkout", "-q", "main")
        self.write("main.txt", "main\n")
        git(self.repo, "add", "main.txt")
        git(self.repo, "commit", "-q", "-m", "main")
        git(self.repo, "merge", "-q", "-m", "an octopus, long since pushed", "b1", "b2")
        git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.write("later.txt", "later\n")
        git(self.repo, "add", "later.txt")
        self.assertPasses(self.check())

    def test_a_tracked_config_cannot_extend_a_file_by_path(self) -> None:
        for spelling in ('[extend]\npath = "{}"\n', '[Extend]\nPath = "{}"\n', '"extend.path" = "{}"\n',
                         'extend.PATH = "{}"\n'):
            with self.subTest(spelling):
                self.setUp()
                self.write(".gitleaks.local.toml", ALLOW)
                self.write(".gitleaks.toml", spelling.format(".gitleaks.local.toml"))
                git(self.repo, "add", ".gitleaks.toml")
                self.stage_secret()
                self.assertFails(self.check(LINTEL_OWNER="1"), "extends a file by path")
                git(self.repo, "commit", "-q", "-m", "a commit the hooks never saw")
                self.assertFails(self.push(), "extends a file by path")

    def test_renaming_an_allowed_file_does_not_hide_its_secret(self) -> None:
        self.write(".gitleaks.toml", ALLOW)
        git(self.repo, "add", ".gitleaks.toml")
        self.stage_secret()
        git(self.repo, "commit", "-q", "-m", "an allowed fixture")
        git(self.repo, "mv", "settings.env", "prod.env")
        self.assertFails(self.check(), "gitleaks found a secret in the staged changes", "prod.env")
        git(self.repo, "commit", "-q", "-m", "a rename the hooks never saw")
        self.assertFails(self.push(), "gitleaks found a secret in a pushed commit", "prod.env")

    def test_a_secret_added_in_an_octopus_merge_fails(self) -> None:
        for branch in ("b1", "b2"):
            git(self.repo, "checkout", "-q", "-b", branch, "main")
            self.write(f"{branch}.txt", f"{branch}\n")
            git(self.repo, "add", f"{branch}.txt")
            git(self.repo, "commit", "-q", "-m", branch)
        git(self.repo, "checkout", "-q", "main")
        self.write("main.txt", "main\n")
        git(self.repo, "add", "main.txt")
        git(self.repo, "commit", "-q", "-m", "main")
        git(self.repo, "merge", "-q", "--no-commit", "b1", "b2")
        self.stage_secret()
        self.assertFails(self.check(), "gitleaks found a secret in the staged changes", "settings.env")
        git(self.repo, "commit", "-q", "-m", "an octopus the hooks never saw")
        self.assertFails(self.push(), "gitleaks found a secret in a pushed commit", "settings.env")

    def test_a_secret_staged_mid_merge_fails(self) -> None:
        git(self.repo, "checkout", "-q", "-b", "side")
        self.write("side.txt", "side\n")
        git(self.repo, "add", "side.txt")
        git(self.repo, "commit", "-q", "-m", "side")
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "merge", "-q", "--no-ff", "--no-commit", "side")
        self.stage_secret()
        self.assertFails(self.check(), "gitleaks found a secret in the staged changes", "settings.env")

    def test_lintel_must_match_the_staged_pin(self) -> None:
        (self.repo / ".lint-config").unlink()
        git(self.tmp, "clone", "-q", "--shared", str((ROOT / ".lint-config").resolve()), str(self.repo / ".lint-config"))
        git(self.repo, "add", "-f", ".lint-config")
        git(self.repo, "commit", "-q", "-m", "pin lintel")
        self.assertPasses(self.check())
        rule = next(path for path in git(self.repo / ".lint-config", "ls-files").splitlines() if path.endswith(".md"))
        with (self.repo / ".lint-config" / rule).open("a") as edited:
            edited.write("\nweakened\n")
        self.assertFails(self.check(), "The .lint-config checkout differs from the staged pin")
        git(self.repo, "config", "diff.ignoreSubmodules", "all")
        self.assertFails(self.push(), "The .lint-config checkout differs from the pushed pin")

    def test_without_the_pinned_gitleaks_the_check_fails(self) -> None:
        tools = self.repo / ".git" / "lintel-tools"
        if tools.is_symlink():
            tools.unlink()
        else:
            shutil.rmtree(tools, ignore_errors=True)
        result = self.check(**self.fake_gitleaks("8.30.10"))
        self.assertFails(result, "gitleaks 8.30.1 is not installed", "Run: ./scripts/check --install")

    def test_the_hooks_must_be_installed_and_not_redirected(self) -> None:
        (self.repo / ".git" / "hooks" / "pre-push").unlink()
        self.assertFails(self.check(), "The pre-push hook is not installed")
        self.setUp()
        git(self.repo, "config", "core.hooksPath", "elsewhere")
        self.assertFails(self.check(), "core.hooksPath is set")

    def test_a_clean_first_commit_of_a_branch_passes(self) -> None:
        git(self.repo, "checkout", "-q", "--orphan", "fresh")
        self.assertPasses(self.check())

    def test_a_push_run_by_hand_checks_head(self) -> None:
        self.assertPasses(self.check("--pre-push"))
        self.stage_secret()
        git(self.repo, "commit", "-q", "-m", "a commit the hooks never saw")
        self.assertFails(self.check("--pre-push"), "gitleaks found a secret in a pushed commit")

    def test_a_push_of_another_branch_is_checked_without_checking_it_out(self) -> None:
        git(self.repo, "checkout", "-q", "-b", "other")
        self.write("other.txt", "other\n")
        git(self.repo, "add", "other.txt")
        git(self.repo, "commit", "-q", "-m", "other")
        git(self.repo, "checkout", "-q", "main")
        result = self.check("--pre-push", PRE_COMMIT_LOCAL_BRANCH="refs/heads/other")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Pushing a ref other than HEAD", result.stdout)

    def test_a_secret_in_the_first_commit_of_a_branch_fails(self) -> None:
        git(self.repo, "config", "log.showRoot", "false")
        git(self.repo, "checkout", "-q", "--orphan", "fresh")
        self.stage_secret()
        self.assertFails(self.check(), "gitleaks found a secret in the staged changes", "settings.env")

    def test_a_secret_already_on_the_remote_does_not_fail_a_merge_of_it(self) -> None:
        start = git(self.repo, "rev-parse", "HEAD")
        self.stage_secret()
        git(self.repo, "commit", "-q", "-m", "an old secret, already pushed")
        git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(self.repo, "checkout", "-q", "-b", "feature", start)
        self.write("feature.txt", "feature\n")
        git(self.repo, "add", "feature.txt")
        git(self.repo, "commit", "-q", "-m", "feature")
        git(self.repo, "merge", "-q", "--no-commit", "origin/main")
        self.assertPasses(self.check())
        git(self.repo, "commit", "-q", "-m", "merge main")
        self.assertPasses(self.push())

    def test_the_gitleaks_settings_the_commit_tracks_are_honored(self) -> None:
        self.write(".gitleaks.toml", ALLOW)
        git(self.repo, "add", ".gitleaks.toml")
        self.stage_secret()
        self.assertPasses(self.check(LINTEL_OWNER="1"))
        git(self.repo, "rm", "-q", "--cached", ".gitleaks.toml")
        (self.repo / ".gitleaks.toml").unlink()
        self.write(".gitleaksignore", "settings.env:aws-access-token:1\n")
        git(self.repo, "add", ".gitleaksignore")
        self.assertPasses(self.check(LINTEL_OWNER="1"))

    def test_a_push_with_uncommitted_changes_is_refused(self) -> None:
        self.write("AGENTS.md", (self.repo / "AGENTS.md").read_text() + "\nmore\n")
        self.assertFails(self.push(), "Uncommitted changes")

    def test_a_push_with_untracked_files_is_refused(self) -> None:
        self.write("notes.py", "x = 1\n")
        self.assertFails(self.push(), "Uncommitted changes")

    def fake_gitleaks(self, version: str, status: int = 0, say: str = "12:00PM ERR [git] fatal: bad revision") -> dict[str, str]:
        """A gitleaks on PATH that reports `version`, and scans by printing `say` (by default the error gitleaks prints
        when git log fails), then exiting with `status` (gitleaks itself exits 0 there)."""
        bin_dir = self.repo.parent / "bin"
        bin_dir.mkdir(exist_ok=True)
        script = f'#!/bin/sh\n[ "$1" = version ] && {{ echo {version}; exit 0; }}\necho "{say}"\nexit {status}\n'
        (bin_dir / "gitleaks").write_text(script)
        (bin_dir / "gitleaks").chmod(0o755)
        return {"PATH": f"{bin_dir}:{os.environ['PATH']}"}

    def test_a_scan_gitleaks_could_not_run_fails_closed(self) -> None:
        self.assertFails(self.check(**self.fake_gitleaks("8.30.1")), "gitleaks could not scan", "bad revision")

    def test_a_gitleaks_failure_with_no_finding_fails_closed(self) -> None:
        self.assertFails(self.check(**self.fake_gitleaks("8.30.1", status=2, say="")), "gitleaks could not scan (exit 2)")

    def test_only_the_pinned_gitleaks_version_is_taken_from_path(self) -> None:
        self.assertPasses(self.check(**self.fake_gitleaks("8.30.10", status=1)))

    def test_a_commit_of_named_paths_is_checked_as_git_commits_it(self) -> None:
        hook = self.repo / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\n# pre-commit stand-in that runs the gate\nexec ./scripts/check\n")
        hook.chmod(0o755)
        self.write("app.py", "x = 1\n")
        git(self.repo, "add", "app.py")
        self.write("app.py", f"import os  {NOQA}\n")
        result = run(self.repo, "git", "commit", "-q", "-m", "a named path", "--", "app.py")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("lacks `reason=", result.stdout + result.stderr)
        self.write("app.py", "x = 1\n")
        result = run(self.repo, "git", "commit", "-q", "-m", "a named path", "--", "app.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


@unittest.skipUnless((ROOT / "pyproject.toml").is_file() and shutil.which("uv"), "needs this repo's Python project")
class StagedPython(Repo):
    """With the Python project kept, the tests run against the staged src, not the working tree's."""

    left_out = LEFT_OUT - {"pyproject.toml", "uv.lock"}

    def probe(self, value: int) -> None:
        self.write(f"src/{self.package}/staged_probe.py", f'"""A probe for the gate test."""\n\nVALUE = {value}\n')

    def test_the_tests_import_the_staged_src(self) -> None:
        self.package = next(p.name for p in sorted((self.repo / "src").iterdir()) if (p / "__init__.py").is_file())
        self.write("tests/test_staged_probe.py", f'"""The gate runs the staged src."""\n\nfrom {self.package}.staged_probe '
                   'import VALUE\n\n\ndef test_staged_value() -> None:\n    """The staged probe is imported."""\n'
                   "    assert VALUE == 2\n")
        self.probe(2)
        git(self.repo, "add", "-A")
        self.probe(1)
        self.assertPasses(self.check())
        git(self.repo, "add", "-A")
        self.probe(2)
        self.assertFails(self.check(), "test_staged_value")

    def test_a_pushed_pyproject_must_match_the_lock(self) -> None:
        pyproject = (self.repo / "pyproject.toml").read_text()
        self.write("pyproject.toml", pyproject.replace(', "httpx>=0.28"', ""))
        git(self.repo, "commit", "-q", "-am", "a stale lock the hooks never saw")
        result = self.check("--pre-push", PRE_COMMIT_FROM_REF="0" * 40, PRE_COMMIT_TO_REF=git(self.repo, "rev-parse", "HEAD"))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")  # and the lock was not rewritten

    def test_a_staged_pyproject_must_match_the_staged_lock(self) -> None:
        pyproject = (self.repo / "pyproject.toml").read_text()
        self.assertIn(', "httpx>=0.28"', pyproject)
        self.write("pyproject.toml", pyproject.replace(', "httpx>=0.28"', ""))
        git(self.repo, "add", "pyproject.toml")
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("uv.lock", result.stderr)  # uv's own message



@unittest.skipUnless((ROOT / "package.json").is_file() and (ROOT / "node_modules").is_dir()
                     and (ROOT / ".astro").is_dir(), "needs an astro project with node_modules and generated types")
class StagedNode(Repo):
    """With the node project kept, typed lint rules judge the staged code, with astro's generated types."""

    left_out = LEFT_OUT - {"package.json", "package-lock.json"}

    def setUp(self) -> None:
        super().setUp()
        (self.repo / "node_modules").symlink_to(ROOT / "node_modules")
        shutil.copytree(ROOT / ".astro", self.repo / ".astro")
        with (self.repo / ".git" / "info" / "exclude").open("a") as exclude:
            exclude.write("node_modules\n")

    def test_typed_lint_rules_judge_the_staged_code(self) -> None:
        floating = "import { getCollection } from 'astro:content'\n\nexport function probe(): void {\n  getCollection('blog')\n}\n"
        awaited = floating.replace("  getCollection('blog')", "  void getCollection('blog')")
        self.write("src/staged-probe.ts", floating)
        git(self.repo, "add", "src/staged-probe.ts")
        self.write("src/staged-probe.ts", awaited)
        self.assertFails(self.check(), "no-floating-promises")
        git(self.repo, "add", "src/staged-probe.ts")
        self.write("src/staged-probe.ts", floating)
        self.assertPasses(self.check())


if __name__ == "__main__":
    sys.exit(0 if unittest.main(exit=False).result.wasSuccessful() else 1)
