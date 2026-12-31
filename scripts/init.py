"""Turn a fresh copy of the template into your project: rename it, keep one language or both, and delete the
template's own files, this script included. It only changes files. You review and commit them."""

import argparse
import keyword
import re
import shutil
import subprocess
import sys
from pathlib import Path

PYTHON_FILES = ("pyproject.toml", "uv.lock", "ruff.toml", "pyrightconfig.json", ".importlinter", "src", "tests")
# Not eslint-suppressions.json: lintel refuses to delete a list of exceptions, even an empty one.
TYPESCRIPT_FILES = ("package.json", "package-lock.json", "eslint.config.js", "tsconfig.json", "knip.json",
                    ".dependency-cruiser.cjs", "web", "tools")
TEMPLATE_FILES = ("LICENSE", "docs/images", ".github/template", ".github/workflows/template.yml", "scripts/init.py")

# What the unused language leaves behind: its files, the manifest its steps in lintel.toml wait for, and the lines
# about it in the docs, which carry its label.
UNUSED = {"python": (TYPESCRIPT_FILES, 'when_exists = "package.json"', "TypeScript:"),
          "ts": (PYTHON_FILES, 'when_exists = "pyproject.toml"', "Python:")}
INSTALL = {"both": ("npm install", "uv sync"), "python": ("uv sync",), "ts": ("npm install",)}
# Import names the project already uses, which a package of the same name would hide.
TAKEN = {"httpx", "pydantic", "pytest", "tests", "repo_template"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def refusal(name: str, package: str) -> str | None:
    if not re.fullmatch(r"[a-z][a-z0-9]*([-_][a-z0-9]+)*", name):
        return f"{name!r} can't be a package name. Use lowercase letters, digits and hyphens, starting with a letter."
    if keyword.iskeyword(package) or package in sys.stdlib_module_names or package in TAKEN:
        return f"{name!r} is already the name of something in Python. Pick another."
    if not Path("src/repo_template").is_dir():
        return "This is not a fresh copy of the template: src/repo_template is missing."
    if git("status", "--porcelain"):
        return "You have uncommitted changes. Commit or discard them first, so that this script's changes are easy to review."
    return None


def delete(paths: tuple[str, ...]) -> None:
    for path in map(Path, paths):
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)


def drop_language(files: tuple[str, ...], manifest: str, label: str) -> None:
    delete(files)
    config = Path("lintel.toml")
    blocks = config.read_text(encoding="utf-8").rstrip("\n").split("\n\n")
    config.write_text("\n\n".join(b for b in blocks if manifest not in b) + "\n", encoding="utf-8")
    for page in (Path("AGENTS.md"), *Path("docs").rglob("*.md")):
        lines = page.read_text(encoding="utf-8").splitlines(keepends=True)
        page.write_text("".join(line for line in lines if label not in line), encoding="utf-8")


def rename(project: str, package: str) -> None:
    for path in (Path(name) for name in git("ls-files", "-z").split("\0") if name):
        if path.is_file() and not path.is_symlink():
            text = path.read_text(encoding="utf-8")
            renamed = text.replace("repo_template", package).replace("repo-template", project)
            if renamed != text:
                path.write_text(renamed, encoding="utf-8")
    source = Path("src/repo_template")
    if source.is_dir():
        source.rename(source.with_name(package))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="your project's name, such as order-desk")
    parser.add_argument("--stack", choices=("both", "python", "ts"), default="both", help="the languages to keep")
    args = parser.parse_args()
    project, package = args.name.replace("_", "-"), args.name.replace("-", "_")
    problem = refusal(args.name, package)
    if problem:
        sys.stderr.write(f"{problem}\nNothing was changed.\n")
        return 1

    delete(TEMPLATE_FILES)
    if args.stack in UNUSED:
        drop_language(*UNUSED[args.stack])
    Path("README.md").write_text(f"# {project}\n\nSay what this project does, and for whom.\n\n"
                                 "To set it up and work on it, see [AGENTS.md](AGENTS.md).\n", encoding="utf-8")
    rename(project, package)

    steps = (*INSTALL[args.stack], "./scripts/check --install", "git add -A",
             f'LINTEL_OWNER=1 git commit -m "Start {project}"', "LINTEL_OWNER=1 git push")
    sys.stdout.write(f"This is now {project}. Look over the changes, then run these in your own terminal:\n\n"
                     + "".join(f"    {step}\n" for step in steps)
                     + "\nLINTEL_OWNER=1 is how you approve a change to the project's checks. Ordinary commits don't need it.\n"
                     "The template's MIT license was removed, so add the license you want.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
