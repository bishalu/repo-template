"""Makes projects from this template with the README's own commands, then works in them as their owner would.
Every project is a throwaway copy with a local remote. The setup script deletes this file.

Run: python3 .github/template/acceptance_test.py"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SWITCH = "LINTEL_OWNER"
# The README's example.
NETWORK_IN_CORE = {"src/order_desk/core/pricing.py": "import httpx\n\nCLIENT = httpx.Client()\n"}
REFUSAL = "order_desk.core is not allowed to import httpx"


def run(cwd: Path, *command: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k not in (SWITCH, "VIRTUAL_ENV")}
    for who in ("AUTHOR", "COMMITTER"):
        env |= {f"GIT_{who}_NAME": "t", f"GIT_{who}_EMAIL": "t@t"}
    return subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, check=False)


def ok(result: subprocess.CompletedProcess[str]) -> str:
    if result.returncode != 0:
        raise AssertionError(f"{result.args} exited {result.returncode}\n{result.stdout}{result.stderr}")
    return result.stdout


def readme_commands() -> list[str]:
    block = re.search(r"^```sh\n(gh repo create .*?)^```$", (ROOT / "README.md").read_text(), re.M | re.S)
    if not block:
        raise AssertionError("README.md has no block that starts with gh repo create")
    return block[1].splitlines()


class Template(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def refused(self, result: subprocess.CompletedProcess[str], *messages: str) -> None:
        said = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, said)
        for message in messages:
            self.assertIn(message, said)

    def copy(self, name: str) -> Path:
        """What GitHub makes from a template: its files and submodule in one new commit, already on the remote."""
        project, remote = self.tmp / name, self.tmp / f"{name}.git"
        ok(run(self.tmp, "git", "clone", "-q", "--no-local", str(ROOT), str(project)))
        ok(run(project, "git", "checkout", "-q", "--orphan", "fresh"))
        ok(run(project, "git", "commit", "-q", "-m", "Initial commit"))
        ok(run(project, "git", "branch", "-q", "-M", "main"))
        ok(run(self.tmp, "git", "init", "-q", "--bare", str(remote)))
        ok(run(project, "git", "remote", "set-url", "origin", str(remote)))
        ok(run(project, "git", "push", "-q", "-u", "origin", "main"))
        return project

    def scaffold(self, stack: str) -> tuple[Path, list[str]]:
        """Runs the README's commands, with copy() for its first line. Returns the commands the script printed."""
        create, enter, *rest = readme_commands()
        name = enter.removeprefix("cd ")
        self.assertIn(f"repo create {name} ", create)
        project = self.copy(name)
        printed = ""
        for command in rest:
            printed = ok(run(project, "bash", "-c", command.replace("--stack both", f"--stack {stack}")))
        return project, re.findall(r"^    (.+)$", printed, re.M)

    def write(self, project: Path, files: dict[str, str]) -> None:
        for name, text in files.items():
            (project / name).parent.mkdir(parents=True, exist_ok=True)
            (project / name).write_text(text)
        ok(run(project, "git", "add", "-A"))

    def works(self, stack: str, clean: dict[str, str], bad: dict[str, str], rule: str) -> Path:
        project, steps = self.scaffold(stack)
        for step in steps:
            if step.startswith(f"{SWITCH}=1 git commit"):
                self.refused(run(project, "git", "commit", "-q", "-m", "without the owner"), SWITCH)
            ok(run(project, "bash", "-c", step))
        self.assertEqual(ok(run(project, "git", "status", "--porcelain")), "")
        left = run(project, "git", "grep", "-nIE", "repo.template|check_test|acceptance_test|scripts/init")
        self.assertEqual(left.stdout, "", "something of the template is left")

        self.write(project, clean)
        ok(run(project, "git", "commit", "-q", "-m", "ordinary work"))
        ok(run(project, "git", "push", "-q"))
        self.write(project, bad)
        self.refused(run(project, "git", "commit", "-q", "-m", "a mistake"), rule)
        ok(run(project, "git", "reset", "-q", "--hard"))
        return project

    def test_both_languages(self) -> None:
        self.works("both", {"docs/notes.md": "# Notes\n"}, NETWORK_IN_CORE, REFUSAL)

    def test_python_only(self) -> None:
        project = self.works("python", {"tests/test_more.py": "def test_more() -> None:\n    assert 1 + 1 == 2\n"},
                             NETWORK_IN_CORE, REFUSAL)
        manifest = (project / "pyproject.toml").read_text()
        self.write(project, {"pyproject.toml": manifest.replace('"httpx', '"idna>=3", "httpx')})
        self.refused(run(project, "git", "commit", "-q", "-m", "stale lock"), "uv.lock")

    def test_typescript_only(self) -> None:
        self.works("ts", {"docs/notes.md": "# Notes\n"},
                   {"web/src/core/bad.ts": "import '../app/main.js';\n"}, "core-is-pure")

    def test_a_name_or_state_it_cannot_use_changes_nothing(self) -> None:
        project = self.copy("order-desk")
        for name in ("2bad", "json", "Order", "pydantic", "class"):
            with self.subTest(name):
                self.refused(run(project, "python3", "scripts/init.py", name), "Nothing was changed")
        (project / "mine.txt").write_text("work\n")
        self.refused(run(project, "python3", "scripts/init.py", "order-desk"), "uncommitted changes")
        self.assertEqual(ok(run(project, "git", "status", "--porcelain")), "?? mine.txt\n")


if __name__ == "__main__":
    unittest.main()
