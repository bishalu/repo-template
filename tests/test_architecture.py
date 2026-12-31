"""The layer check refuses what core may not import."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def lint_imports(copy: Path, line: str) -> subprocess.CompletedProcess[str]:
    """Runs the check on a copy of the code, with one more line in core."""
    shutil.copy(ROOT / ".importlinter", copy)
    shutil.copytree(ROOT / "src" / "repo_template", copy / "repo_template")
    with (copy / "repo_template" / "core" / "greeting.py").open("a", encoding="utf-8") as core:
        core.write(f"\n{line}\n")
    return subprocess.run(["lint-imports", "--no-cache"], cwd=copy, capture_output=True, text=True, check=False)


def test_core_as_it_is_passes(tmp_path: Path) -> None:
    result = lint_imports(tmp_path, "")
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    "line", ["import httpx", "import os", "import logging", "from repo_template.settings import load_settings"]
)
def test_core_cannot_reach_outside(tmp_path: Path, line: str) -> None:
    result = lint_imports(tmp_path, line)
    assert result.returncode == 1
    assert "core is pure" in result.stdout
