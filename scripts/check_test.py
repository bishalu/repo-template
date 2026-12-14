"""End-to-end tests for the gate (lintel's, configured by lintel.toml): real commits and pushes through the hooks.

    python3 -I scripts/check_test.py

Each test clones a throwaway repo built from this tree's tracked files, minus the stack manifests (so only the
stack-independent checks run) and this test. lintel is a real submodule at the pin this checkout's index holds, and
the clone pushes to its own bare remote, with the hooks `./scripts/check --install` writes. A test whose result the
move from the pre-commit framework gate to lintel v0.3.0's flipped says so, naming its row in Appendix A of the lintel
v0.3.0 plan.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINTEL = (ROOT / ".lint-config").resolve()
GUARD = ROOT / ".claude" / "hooks" / "guard_bash.py"
FAKE_KEY = "AKIA" + "Z4OQPLM3XNVXY7HA"
NOQA = "# no" + "qa: F401"
ALLOW = "[extend]\nuseDefault = true\n[allowlist]\npaths = ['settings[.]env']\n"  # gitleaks: skip settings.env
CLEAN = '"""A probe for the gate tests."""\n\nVALUE = 1\n'
LEFT_OUT = {"package.json", "package-lock.json", "pyproject.toml", "uv.lock", "scripts/check_test.py"}
HOOKS = ("pre-commit", "pre-push")


def run(cwd: Path, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
    clean = {k: v for k, v in os.environ.items()
             if not k.startswith(("GIT_", "PRE_COMMIT_")) or k == "PRE_COMMIT_HOME"}
    clean.pop("LINTEL_OWNER", None)
    return subprocess.run(list(args), cwd=cwd, env={**clean, **env}, stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, check=False)


def git(cwd: Path, *args: str) -> str:
    result = run(cwd, "git", *args)
    if result.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {result.stdout}{result.stderr}")
    return result.stdout.strip()


def output(result: subprocess.CompletedProcess[str]) -> str:
    return result.stdout + result.stderr


def pinned_gitleaks_on_path() -> str | None:
    found = shutil.which("gitleaks")
    if found and subprocess.run([found, "version"], capture_output=True, text=True, check=False).stdout.strip() == "8.30.1":
        return str(Path(found).resolve())
    return None


PATH_GITLEAKS = pinned_gitleaks_on_path()
FRAMEWORK: dict[str, str] = {}  # the pre-commit framework's hook bodies, once written


class Repo(unittest.TestCase):
    """A throwaway clone of this tree's gate files with lintel, gitleaks, the installed hooks and a bare remote."""

    left_out = LEFT_OUT
    tmp: Path
    origin: Path
    hooks: dict[str, str]

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp())
        base = cls.tmp / "base"
        base.mkdir()
        for path in git(ROOT, "ls-files").splitlines():
            if path in cls.left_out or not (ROOT / path).is_file():
                continue
            (base / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / path, base / path)
        git(base, "init", "-q", "-b", "main")
        git(base, "add", "-A")
        git(base, "update-index", "--add", "--cacheinfo", f"160000,{git(ROOT, 'rev-parse', ':.lint-config')},.lint-config")
        git(base, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "gate files")
        cls.origin = cls.tmp / "origin.git"
        git(cls.tmp, "clone", "-q", "--bare", str(base), str(cls.origin))
        cls.hooks = cls.install(cls.clone(cls.tmp / "seed", cls.origin), "./scripts/check", "--install")

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def clone(cls, dest: Path, remote: Path) -> Path:
        git(dest.parent, "clone", "-q", str(remote), str(dest))
        git(dest, "config", "user.email", "t@t")
        git(dest, "config", "user.name", "t")
        git(dest, "config", "submodule..lint-config.url", str(LINTEL))
        git(dest, "-c", "protocol.file.allow=always", "submodule", "update", "--init", "-q", ".lint-config")
        common = Path(git(ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        if (common / "lintel-tools").is_dir():
            (dest / ".git" / "lintel-tools").symlink_to(common / "lintel-tools")
        elif PATH_GITLEAKS:  # pinned gitleaks only on PATH: link it where the gate looks once a test hides PATH's copy
            (dest / ".git" / "lintel-tools" / "gitleaks-8.30.1").mkdir(parents=True)
            (dest / ".git" / "lintel-tools" / "gitleaks-8.30.1" / "gitleaks").symlink_to(PATH_GITLEAKS)
        return dest

    @classmethod
    def install(cls, seed: Path, *command: str) -> dict[str, str]:
        result = run(seed, *command)
        if result.returncode != 0:
            raise AssertionError(f"{' '.join(command)}: {output(result)}")
        return {hook: (seed / ".git" / "hooks" / hook).read_text() for hook in HOOKS}

    @classmethod
    def framework_hooks(cls) -> dict[str, str]:
        """What `uvx pre-commit install` writes: the hooks of a clone not yet switched to lintel's."""
        if not FRAMEWORK:
            FRAMEWORK.update(cls.install(cls.clone(cls.tmp / "framework", cls.origin), "uvx", "-q", "pre-commit", "install"))
        return FRAMEWORK

    def setUp(self) -> None:
        work = Path(tempfile.mkdtemp(dir=self.tmp))
        self.addCleanup(shutil.rmtree, work, True)  # each clone goes as soon as its test ends
        git(work, "clone", "-q", "--bare", str(self.origin), str(work / "remote.git"))
        self.repo = self.clone(work / "repo", work / "remote.git")
        self.put_hooks(self.hooks)

    def put_hooks(self, hooks: dict[str, str]) -> None:
        for hook, body in hooks.items():
            (self.repo / ".git" / "hooks" / hook).write_text(body)
            (self.repo / ".git" / "hooks" / hook).chmod(0o755)

    def write(self, path: str, text: str) -> None:
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_text(text)

    def stage(self, path: str, text: str) -> None:
        self.write(path, text)
        git(self.repo, "add", path)

    def stage_secret(self, path: str = "settings.env") -> None:
        self.stage(path, f"AWS_ACCESS_KEY_ID={FAKE_KEY}\n")

    def commit(self, message: str = "a change", *paths: str, **env: str) -> subprocess.CompletedProcess[str]:
        """git commit through the installed pre-commit hook."""
        return run(self.repo, "git", "commit", "-q", "-m", message, *(("--", *paths) if paths else ()), **env)

    def commit_unchecked(self, message: str = "a commit the hooks never saw") -> None:
        git(self.repo, "commit", "-q", "--no-verify", "-m", message)

    def push(self, *refs: str, **env: str) -> subprocess.CompletedProcess[str]:
        """git push to the clone's bare remote through the installed pre-push hook."""
        return run(self.repo, "git", "push", "-q", "origin", *(refs or ("HEAD",)), **env)

    def check(self, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
        """./scripts/check run by hand."""
        return run(self.repo, "./scripts/check", *args, **env)

    def assertFails(self, result: subprocess.CompletedProcess[str], *texts: str) -> None:
        self.assertNotEqual(result.returncode, 0, output(result))
        for text in texts:
            self.assertIn(text, output(result))

    def assertPasses(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(result.returncode, 0, output(result))
        self.assertIn("All checks passed.", output(result))

    def assertNoSecret(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertNotIn(FAKE_KEY, output(result))


class Gate(Repo):
    def test_a_clean_commit_and_push_pass(self) -> None:
        self.stage("app.py", CLEAN)
        self.assertPasses(self.commit())
        self.assertPasses(self.push())

    def test_the_stack_halves_are_skipped_when_their_manifests_are_absent(self) -> None:
        self.stage("app.py", CLEAN)
        result = self.commit()
        self.assertPasses(result)
        for half in ("eslint", "vitest", "pytest", "pyright"):
            self.assertNotIn(half, output(result))

    def test_bad_staged_content_fails_though_the_working_tree_is_clean(self) -> None:
        self.stage("app.py", f"import os  {NOQA}\n")
        self.write("app.py", CLEAN)
        self.assertFails(self.commit(), "app.py", "lacks `reason=")

    def test_clean_staged_content_passes_though_the_working_tree_is_bad(self) -> None:
        self.stage("app.py", CLEAN)
        self.write("app.py", f"import os  {NOQA}\n")
        self.write("untracked.py", f"import sys  {NOQA}\n")
        agents = (self.repo / "AGENTS.md").read_text()
        self.write("AGENTS.md", agents + "\n[gone](docs/no-such-file.md)\n")
        self.assertPasses(self.commit())

    def test_an_unstaged_lint_config_edit_does_not_change_the_commit_check(self) -> None:
        """Plan U10 lists this as a row 20 flip; this gate already judged the staged snapshot, so it holds on both."""
        self.stage("app.py", 'import os\n\nos.environ["PYTHONPATH"] = "lib"\n')
        self.write("sgconfig.yml", "ruleDirs: []\n")
        self.assertFails(self.commit(), "app.py", "PYTHONPATH")

    def test_a_lint_config_change_needs_the_owner(self) -> None:
        self.stage("ruff.toml", (self.repo / "ruff.toml").read_text() + "# tightened later\n")
        self.assertFails(self.commit(), "ruff.toml", "LINTEL_OWNER=1")
        self.assertPasses(self.commit(LINTEL_OWNER="1"))

    def test_a_suppression_the_hooks_never_saw_fails_the_push(self) -> None:
        self.stage("app.py", f"import os  {NOQA}\n")
        self.commit_unchecked()
        self.assertFails(self.push(), "app.py", "lacks `reason=")

    def test_a_staged_dead_doc_link_fails_though_the_working_tree_fixed_it(self) -> None:
        agents = (self.repo / "AGENTS.md").read_text()
        self.stage("AGENTS.md", agents + "\n[gone](docs/no-such-file.md)\n")
        self.write("AGENTS.md", agents)
        self.assertFails(self.commit(), "no-such-file.md")

    def test_an_unscanned_shell_script_fails(self) -> None:
        self.stage("tools/deploy", "#!/usr/bin/env bash\necho deploy\n")
        self.assertFails(self.commit(), "tools/deploy")

    def test_a_staged_secret_fails_and_is_not_printed(self) -> None:
        self.stage_secret()
        result = self.commit()
        self.assertFails(result, "gitleaks found a secret in the staged changes", "settings.env")
        self.assertNoSecret(result)

    def test_a_secret_in_a_pushed_commit_fails_the_push(self) -> None:
        self.stage_secret()
        self.commit_unchecked()
        result = self.push()
        self.assertFails(result, "gitleaks found a secret in a pushed commit", "settings.env")
        self.assertNoSecret(result)

    def test_a_push_of_another_branch_with_a_secret_is_scanned(self) -> None:
        git(self.repo, "checkout", "-q", "-b", "other")
        self.stage_secret()
        self.commit_unchecked()
        git(self.repo, "checkout", "-q", "main")
        result = self.push("other")
        self.assertFails(result, "gitleaks found a secret in a pushed commit", "settings.env")
        self.assertNoSecret(result)

    def test_a_run_by_hand_judges_the_staged_snapshot(self) -> None:
        """Flipped (row 20): the old gate refused unstaged or untracked work when run by hand; lintel's judges only
        the staged snapshot, as the hook does."""
        self.write("app.py", f"import os  {NOQA}\n")
        self.assertPasses(self.check())
        git(self.repo, "add", "app.py")
        self.assertFails(self.check(), "app.py", "lacks `reason=")

    def test_a_secret_added_in_a_merge_commit_fails_the_push(self) -> None:
        git(self.repo, "checkout", "-q", "-b", "side")
        self.stage("side.txt", "side\n")
        self.commit_unchecked("side")
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "merge", "-q", "--no-ff", "--no-commit", "side")
        self.stage_secret()
        self.commit_unchecked("a merge the hooks never saw")
        result = self.push()
        self.assertFails(result, "gitleaks found a secret in a pushed commit", "settings.env")
        self.assertNoSecret(result)

    def test_gitleaks_settings_outside_the_judged_commit_cannot_allow_a_secret(self) -> None:
        self.write(".gitleaks.toml", ALLOW)
        self.write("permissive.toml", ALLOW)
        self.stage_secret()
        self.write(".gitleaksignore", "settings.env:aws-access-token:1\n")
        loose = {"GITLEAKS_CONFIG": str(self.repo / "permissive.toml"), "GITLEAKS_CONFIG_TOML": ALLOW}
        self.assertFails(self.commit(**loose), "gitleaks found a secret in the staged changes", "settings.env")
        self.commit_unchecked()
        result = self.push(**loose)
        self.assertFails(result, "gitleaks found a secret in a pushed commit", "settings.env")
        self.assertNoSecret(result)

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
                self.assertFails(self.commit(), "gitleaks found a secret in the staged changes", "settings.env")
                self.commit_unchecked()
                self.assertFails(self.push(), "gitleaks found a secret in a pushed commit", "settings.env")

    def test_a_replace_ref_cannot_hide_a_secret(self) -> None:
        self.stage_secret()
        secret = git(self.repo, "rev-parse", ":settings.env")
        (self.repo.parent / "clean.txt").write_text("nothing here\n")
        clean = git(self.repo, "hash-object", "-w", str(self.repo.parent / "clean.txt"))
        git(self.repo, "replace", secret, clean)
        self.assertFails(self.commit(), "gitleaks found a secret in the staged changes", "settings.env")
        self.commit_unchecked()
        self.assertFails(self.push(), "gitleaks found a secret in a pushed commit", "settings.env")

    def test_an_old_octopus_merge_does_not_fail_later_commits(self) -> None:
        for branch in ("b1", "b2"):
            git(self.repo, "checkout", "-q", "-b", branch, "main")
            self.stage(f"{branch}.txt", f"{branch}\n")
            if branch == "b1":
                self.stage_secret()
            self.commit_unchecked(branch)
        git(self.repo, "checkout", "-q", "main")
        self.stage("main.txt", "main\n")
        self.commit_unchecked("main")
        git(self.repo, "merge", "-q", "--no-verify", "-m", "an octopus, long since pushed", "b1", "b2")
        git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.stage("later.txt", "later\n")
        self.assertPasses(self.commit())

    def test_a_tracked_config_cannot_extend_a_file_by_path(self) -> None:
        for spelling in ('[extend]\npath = "{}"\n', '[Extend]\nPath = "{}"\n', '"extend.path" = "{}"\n',
                         'extend.PATH = "{}"\n'):
            with self.subTest(spelling):
                self.setUp()
                self.write(".gitleaks.local.toml", ALLOW)
                self.stage(".gitleaks.toml", spelling.format(".gitleaks.local.toml"))
                self.stage_secret()
                self.assertFails(self.commit(LINTEL_OWNER="1"), "extends a file by path")
                self.commit_unchecked()
                self.assertFails(self.push(LINTEL_OWNER="1"), "extends a file by path")

    def test_renaming_an_allowed_file_does_not_hide_its_secret(self) -> None:
        self.stage(".gitleaks.toml", ALLOW)
        self.stage_secret()
        self.commit_unchecked("an allowed fixture")
        git(self.repo, "mv", "settings.env", "prod.env")
        self.assertFails(self.commit(), "gitleaks found a secret in the staged changes", "prod.env")
        self.commit_unchecked("a rename the hooks never saw")
        self.assertFails(self.push(LINTEL_OWNER="1"), "gitleaks found a secret in a pushed commit", "prod.env")

    def test_a_secret_added_in_an_octopus_merge_fails(self) -> None:
        for branch in ("b1", "b2"):
            git(self.repo, "checkout", "-q", "-b", branch, "main")
            self.stage(f"{branch}.txt", f"{branch}\n")
            self.commit_unchecked(branch)
        git(self.repo, "checkout", "-q", "main")
        self.stage("main.txt", "main\n")
        self.commit_unchecked("main")
        git(self.repo, "merge", "-q", "--no-commit", "b1", "b2")
        self.stage_secret()
        self.assertFails(self.commit(), "gitleaks found a secret in the staged changes", "settings.env")
        self.commit_unchecked("an octopus the hooks never saw")
        self.assertFails(self.push(), "gitleaks found a secret in a pushed commit", "settings.env")

    def test_a_secret_staged_mid_merge_fails(self) -> None:
        git(self.repo, "checkout", "-q", "-b", "side")
        self.stage("side.txt", "side\n")
        self.commit_unchecked("side")
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "merge", "-q", "--no-ff", "--no-commit", "side")
        self.stage_secret()
        self.assertFails(self.commit(), "gitleaks found a secret in the staged changes", "settings.env")

    def test_lintel_must_be_the_clean_pinned_checkout(self) -> None:
        self.stage("app.py", CLEAN)
        rule = next(path for path in git(self.repo / ".lint-config", "ls-files").splitlines() if path.endswith(".md"))
        with (self.repo / ".lint-config" / rule).open("a") as edited:
            edited.write("\nweakened\n")
        self.assertFails(self.commit(), ".lint-config", "git submodule update")
        self.commit_unchecked()
        self.assertFails(self.push(), ".lint-config", "git submodule update")

    def test_without_the_pinned_gitleaks_the_check_fails(self) -> None:
        tools = self.repo / ".git" / "lintel-tools"
        if tools.is_symlink():
            tools.unlink()
        else:
            shutil.rmtree(tools, ignore_errors=True)
        self.stage("app.py", CLEAN)
        result = self.commit(**self.fake_gitleaks("8.30.10"))
        self.assertFails(result, "gitleaks 8.30.1 is not installed", "Run: ./scripts/check --install")

    def test_the_hooks_must_be_installed_and_not_redirected(self) -> None:
        self.stage("app.py", CLEAN)
        (self.repo / ".git" / "hooks" / "pre-push").unlink()
        self.assertFails(self.commit(), "The pre-push hook is")
        self.setUp()
        self.stage("app.py", CLEAN)
        git(self.repo, "config", "core.hooksPath", "elsewhere")
        self.assertFails(self.check(), "core.hooksPath is set")

    def test_a_clean_first_commit_of_a_branch_passes(self) -> None:
        git(self.repo, "checkout", "-q", "--orphan", "fresh")
        result = self.commit()
        self.assertEqual(result.returncode, 0, output(result))

    def test_a_secret_in_the_first_commit_of_a_branch_fails(self) -> None:
        """Flipped at commit (row 20): lintel's commit tier has nothing to compare an unborn branch's first commit
        against and passes it, where the old gate scanned it; the push still refuses it."""
        git(self.repo, "config", "log.showRoot", "false")
        git(self.repo, "checkout", "-q", "--orphan", "fresh")
        self.stage_secret()
        result = self.commit()  # a new root commit adds the lint config, so only the owner may push it
        self.assertEqual(result.returncode, 0, output(result))
        self.assertFails(self.push("fresh", LINTEL_OWNER="1"), "gitleaks found a secret in a pushed commit", "settings.env")

    def test_a_push_run_by_hand_checks_head(self) -> None:
        self.assertPasses(self.check("--pre-push"))
        self.stage_secret()
        self.commit_unchecked()
        self.assertFails(self.check("--pre-push"), "gitleaks found a secret in a pushed commit")

    def test_a_push_of_another_branch_gets_the_full_checks(self) -> None:
        """Flipped (row 20): the old gate re-ran only the owner and secret checks on a ref other than HEAD; lintel's
        runs every check on each pushed ref, so the dead link fails it."""
        git(self.repo, "checkout", "-q", "-b", "other")
        self.stage("AGENTS.md", (self.repo / "AGENTS.md").read_text() + "\n[gone](docs/no-such-file.md)\n")
        self.commit_unchecked()
        git(self.repo, "checkout", "-q", "main")
        self.assertFails(self.push("other"), "no-such-file.md")

    def test_two_clean_branches_push_at_once(self) -> None:
        for branch in ("one", "two"):
            git(self.repo, "checkout", "-q", "-b", branch, "main")
            self.stage(f"{branch}.txt", f"{branch}\n")
            self.assertPasses(self.commit())
        result = self.push("one", "two")
        self.assertEqual(result.returncode, 0, output(result))
        self.assertEqual(git(self.repo, "ls-remote", "--heads", "origin", "two").split()[0],
                         git(self.repo, "rev-parse", "two"))

    def test_each_ref_of_a_push_is_checked(self) -> None:
        """Flipped (row 20): the pre-commit framework handed the old gate the first pushed ref only, so a secret on the
        second went unchecked; lintel's pre-push hook checks every pushed ref."""
        for branch in ("one", "two"):
            git(self.repo, "checkout", "-q", "-b", branch, "main")
            self.stage(f"{branch}.txt", f"{branch}\n")
            if branch == "two":
                self.stage_secret()
            self.commit_unchecked(branch)
        result = self.push("one", "two")
        self.assertFails(result, "gitleaks found a secret in a pushed commit", "settings.env")
        self.assertNoSecret(result)

    def test_a_secret_already_on_the_remote_does_not_fail_a_merge_of_it(self) -> None:
        start = git(self.repo, "rev-parse", "HEAD")
        self.stage_secret()
        self.commit_unchecked("an old secret, already pushed")
        git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(self.repo, "checkout", "-q", "-b", "feature", start)
        self.stage("feature.txt", "feature\n")
        self.assertPasses(self.commit())
        git(self.repo, "merge", "-q", "--no-commit", "origin/main")
        self.assertPasses(self.commit("merge main"))

    def test_the_gitleaks_settings_the_commit_tracks_are_honored(self) -> None:
        self.stage(".gitleaks.toml", ALLOW)
        self.stage_secret()
        self.assertPasses(self.commit(LINTEL_OWNER="1"))
        self.setUp()
        self.stage(".gitleaksignore", "settings.env:aws-access-token:1\n")
        self.stage_secret()
        self.assertPasses(self.commit(LINTEL_OWNER="1"))

    def test_a_tracked_gitleaks_config_needs_the_owner(self) -> None:
        """Flipped (row 6, KTD6): .gitleaks.toml and .gitleaksignore are owner paths in lintel's gate."""
        self.stage(".gitleaks.toml", ALLOW)
        self.assertFails(self.commit(), "the owner (LINTEL_OWNER=1)", ".gitleaks.toml")
        self.assertPasses(self.commit(LINTEL_OWNER="1"))

    def test_an_inline_gitleaks_allow_is_ignored(self) -> None:
        """Flipped (row 5): lintel's gate ignores `gitleaks:allow` unless lintel.toml sets gitleaks_inline_allow,
        which this repo does not; the old gate honored it."""
        self.stage("settings.env", f"AWS_ACCESS_KEY_ID={FAKE_KEY}  # gitleaks" + ":allow\n")
        self.assertFails(self.commit(), "gitleaks found a secret in the staged changes", "settings.env")

    def test_lintel_toml_needs_the_owner(self) -> None:
        """Flipped (row 6, KTD6): lintel.toml configures lintel's gate, so lintel's baseline_guard owner-gates it."""
        self.stage("lintel.toml", (self.repo / "lintel.toml").read_text() + "# a note\n")
        self.assertFails(self.commit(), "lintel.toml", "LINTEL_OWNER=1")
        self.assertPasses(self.commit(LINTEL_OWNER="1"))

    def test_a_push_with_uncommitted_changes_passes(self) -> None:
        """The pre-commit framework stashes unstaged changes before its push hook runs, so this gate's refusal never
        saw them; lintel's push tier checks each pushed commit in a temporary tree. The same on both."""
        self.write("AGENTS.md", (self.repo / "AGENTS.md").read_text() + "\n[gone](docs/no-such-file.md)\n")
        self.stage("app.py", CLEAN)
        self.commit_unchecked()
        self.assertPasses(self.push())

    def test_a_push_with_untracked_files_passes(self) -> None:
        """Flipped (row 20): the framework stashed no untracked file, so the old gate refused it; lintel's push tier
        checks each pushed commit in a temporary tree, so the working tree no longer matters."""
        self.write("notes.py", f"import os  {NOQA}\n")
        self.stage("app.py", CLEAN)
        self.commit_unchecked()
        self.assertPasses(self.push())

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
        self.stage("app.py", CLEAN)
        self.assertFails(self.commit(**self.fake_gitleaks("8.30.1")), "gitleaks could not scan", "bad revision")

    def test_a_gitleaks_failure_with_no_finding_fails_closed(self) -> None:
        self.stage("app.py", CLEAN)
        self.assertFails(self.commit(**self.fake_gitleaks("8.30.1", status=2, say="")), "gitleaks could not scan (exit 2)")

    def test_only_the_pinned_gitleaks_version_is_taken_from_path(self) -> None:
        self.stage("app.py", CLEAN)
        self.assertPasses(self.commit(**self.fake_gitleaks("8.30.10", status=1)))

    def test_a_commit_of_named_paths_is_checked_as_git_commits_it(self) -> None:
        self.stage("app.py", CLEAN)
        self.write("app.py", f"import os  {NOQA}\n")
        self.assertFails(self.commit("a named path", "app.py"), "lacks `reason=")
        self.write("app.py", CLEAN)
        self.assertPasses(self.commit("a named path", "app.py"))

    def test_a_linked_worktree_without_its_own_lintel_uses_the_main_worktrees(self) -> None:
        """Flipped (row 20, row 4): the old gate refused a linked worktree without its own lintel; lintel's stub
        falls back to the main worktree's when that is a clean checkout of the same pin, and refuses it otherwise."""
        git(self.repo, "worktree", "add", "-q", "-b", "feature", str(self.repo.parent / "wt"))
        wt = self.repo.parent / "wt"
        (wt / "app.py").write_text(CLEAN)
        git(wt, "add", "app.py")
        self.assertPasses(run(wt, "git", "commit", "-q", "-m", "in a linked worktree"))
        self.assertPasses(run(wt, "git", "push", "-q", "origin", "feature"))
        rule = next(path for path in git(self.repo / ".lint-config", "ls-files").splitlines() if path.endswith(".md"))
        with (self.repo / ".lint-config" / rule).open("a") as edited:
            edited.write("\nweakened\n")
        (wt / "app.py").write_text(CLEAN + "OTHER = 2\n")
        git(wt, "add", "app.py")
        self.assertFails(run(wt, "git", "commit", "-q", "-m", "on a dirty main lintel"), "git submodule update")

    def test_a_linked_worktree_with_its_own_lintel_commits_and_pushes(self) -> None:
        git(self.repo, "worktree", "add", "-q", "-b", "feature", str(self.repo.parent / "wt"))
        wt = self.repo.parent / "wt"
        git(wt, "-c", "protocol.file.allow=always", "submodule", "update", "--init", "-q", ".lint-config")
        (wt / "app.py").write_text(CLEAN)
        git(wt, "add", "app.py")
        self.assertPasses(run(wt, "git", "commit", "-q", "-m", "in a linked worktree"))
        self.assertPasses(run(wt, "git", "push", "-q", "origin", "feature"))

    def test_an_owner_edit_that_breaks_the_guard_fails(self) -> None:
        guard = ".claude/hooks/guard_bash.py"
        text = (self.repo / guard).read_text()
        self.assertIn("def main() -> None:\n", text)
        self.stage(guard, text.replace("def main() -> None:\n", "def main() -> None:\n    return\n"))
        self.assertFails(self.commit(), guard, "LINTEL_OWNER=1")
        self.assertFails(self.commit(LINTEL_OWNER="1"), "guard_bash")

    def test_a_clone_still_on_the_pre_commit_framework_runs_the_gate_through_it(self) -> None:
        """Flipped (row 3, KTD7): lintel's gate requires its own hook bodies, so a framework hook runs the gate, which
        refuses and names ./scripts/check --install; --install refuses the framework's hooks and names
        `pre-commit uninstall` (the owner's step). The old gate passed through the framework."""
        self.put_hooks(self.framework_hooks())
        self.stage("app.py", CLEAN)
        result = self.commit()
        self.assertFails(result, "./scripts/check --install")
        self.assertIn("scripts/check", output(result))
        self.assertFails(self.check("--install"), "pre-commit uninstall")


@unittest.skipUnless((ROOT / "pyproject.toml").is_file() and shutil.which("uv"), "needs this repo's Python project")
class StagedPython(Repo):
    """With the Python project kept (a Python-only repo), its half runs, against the staged src."""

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
        result = self.commit()
        self.assertPasses(result)
        self.assertIn("pytest", output(result))
        self.assertNotIn("eslint", output(result))
        git(self.repo, "add", "-A")
        self.probe(2)
        self.assertFails(self.commit(), "test_staged_value")

    def test_a_pushed_pyproject_must_match_the_lock(self) -> None:
        pyproject = (self.repo / "pyproject.toml").read_text()
        self.stage("pyproject.toml", pyproject.replace(', "httpx>=0.28"', ""))
        self.commit_unchecked("a stale lock the hooks never saw")
        self.assertFails(self.push(), "uv.lock")
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")  # and the lock was not rewritten

    def test_a_staged_pyproject_must_match_the_staged_lock(self) -> None:
        pyproject = (self.repo / "pyproject.toml").read_text()
        self.assertIn(', "httpx>=0.28"', pyproject)
        self.stage("pyproject.toml", pyproject.replace(', "httpx>=0.28"', ""))
        self.assertFails(self.commit(), "uv.lock")  # uv's own message


@unittest.skipUnless((ROOT / "package.json").is_file() and (ROOT / "node_modules").is_dir(),
                     "needs this repo's node project with node_modules")
class StagedNode(Repo):
    """With the node project kept (a JS-only repo), its half runs, against the staged code."""

    left_out = LEFT_OUT - {"package.json", "package-lock.json"}

    def setUp(self) -> None:
        super().setUp()
        (self.repo / "node_modules").symlink_to(ROOT / "node_modules")
        with (self.repo / ".git" / "info" / "exclude").open("a") as exclude:
            exclude.write("node_modules\n")

    def test_the_js_half_judges_the_staged_code(self) -> None:
        path = "web/src/core/greeting.ts"
        good = (self.repo / path).read_text() + "// staged by the gate test\n"
        bad = good.replace("): string =>", "): number =>")
        self.assertNotEqual(good, bad)
        self.stage(path, bad)
        self.write(path, good)
        self.assertFails(self.commit(), "greeting.ts")
        self.stage(path, good)
        self.write(path, bad)
        result = self.commit()
        self.assertPasses(result)
        self.assertIn("vitest", output(result))
        self.assertNotIn("pytest", output(result))


class Guard(unittest.TestCase):
    """The agent guard (.claude/hooks/guard_bash.py) on the PreToolUse event Claude Code sends."""

    def denied(self, command: str, **env: str) -> bool:
        event = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}})
        clean = {k: v for k, v in os.environ.items() if k != "LINTEL_OWNER"}
        result = subprocess.run([sys.executable, "-I", str(GUARD)], input=event, capture_output=True, text=True,
                                env={**clean, "CLAUDE_PROJECT_DIR": str(ROOT), **env}, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        return '"permissionDecision": "deny"' in result.stdout

    def test_commands_that_skip_the_gate_are_denied(self) -> None:
        for command in ("git commit --no-verify -m wip", "git commit -n -m wip", "SKIP=check git push",
                        "git -c core.hooksPath=/dev/null commit -m wip", "LINTEL_OWNER=1 git commit -m wip",
                        "pre-commit uninstall"):
            with self.subTest(command):
                self.assertTrue(self.denied(command))

    def test_ordinary_commands_are_allowed(self) -> None:
        for command in ("git status", "git commit -m wip", "./scripts/check", "npm run check"):
            with self.subTest(command):
                self.assertFalse(self.denied(command))

    def test_an_inherited_owner_switch_denies_what_the_hooks_would_judge(self) -> None:
        """Rows 7 and 9: commit, push, rebase and the rest, and `npm run check`, all run the hooks with the owner's
        switch on."""
        for command in ("git commit -m wip", "git push", "git rebase main", "git cherry-pick HEAD", "git pull",
                        "./scripts/check", "npm run check"):
            with self.subTest(command):
                self.assertTrue(self.denied(command, LINTEL_OWNER="1"))
        self.assertFalse(self.denied("git status", LINTEL_OWNER="1"))

    def test_an_env_split_string_is_read(self) -> None:
        """Flipped (lintel v0.3.0's guard; row 9 in the agent-skill-stack migration): env -S runs a string the old
        guard could not read and let through; lintel's guard reads it, and denies one that expands a variable."""
        self.assertTrue(self.denied("env -S 'git commit -n -m wip'"))
        self.assertTrue(self.denied("env -S '${CMD} --no-veri' true"))


if __name__ == "__main__":
    sys.exit(0 if unittest.main(exit=False).result.wasSuccessful() else 1)
