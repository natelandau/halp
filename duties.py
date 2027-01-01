"""Duty tasks for the project."""

from __future__ import annotations

import hashlib
import os
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from duty import duty, tools

from halper.constants import PROJECT_ROOT_PATH, USER_CONFIG_PATH

if TYPE_CHECKING:
    from duty.context import Context

PY_SRC_PATHS = (Path(_) for _ in ("src/", "tests/", "duties.py", "scripts/") if Path(_).exists())
PY_SRC_LIST = tuple(str(_) for _ in PY_SRC_PATHS)
PYTEST_PATHS = ("src", "tests")
# Every tracked file the tests read. A missing path lets the gate skip when it must run.
TEST_GATE_PATHS = (
    "src/",
    "tests/",
    "pyproject.toml",
    "uv.lock",
    ".python-version",
    "duties.py",
)
CI = os.environ.get("CI", "0") in {"1", "true", "yes", ""}


def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from a string.

    Args:
        text (str): String to remove ANSI escape sequences from.

    Returns:
        str: String without ANSI escape sequences.
    """
    ansi_chars = re.compile(r"(\x9B|\x1B\[)[0-?]*[ -\/]*[@-~]")

    # Replace [ with \[ so rich doesn't interpret output as style tags
    return ansi_chars.sub("", text).replace("[", r"\[")


def pyprefix(title: str) -> str:
    """Add a prefix to the title if CI is true.

    Returns:
        str: Title with prefix if CI is true.
    """
    if CI:
        prefix = f"(python{sys.version_info.major}.{sys.version_info.minor})"
        return f"{prefix:14}{title}"
    return title


@duty(silent=True)
def clean(ctx: Context) -> None:
    """Clean the project."""
    ctx.run("rm -rf .cache")
    ctx.run("rm -rf build")
    ctx.run("rm -rf dist")
    ctx.run("rm -rf pip-wheel-metadata")
    ctx.run("find . -type d -name __pycache__ | xargs rm -rf")
    ctx.run("find . -name '.DS_Store' -delete")


@duty
def ruff(ctx: Context) -> None:
    """Check the code quality with ruff."""
    ctx.run(
        tools.ruff.check(*PY_SRC_LIST, fix=False, config="pyproject.toml"),
        title=pyprefix("code quality check"),
        command="ruff check --config pyproject.toml --no-fix src/",
    )


@duty
def format(ctx: Context) -> None:  # noqa: A001
    """Format the code with ruff."""
    ctx.run(
        tools.ruff.format(*PY_SRC_LIST, check=True, config="pyproject.toml"),
        title=pyprefix("code formatting"),
        command="ruff format --check --config pyproject.toml src/",
    )


@duty
def ty(ctx: Context) -> None:
    """Check the code with ty."""
    os.environ["FORCE_COLOR"] = "1"
    ctx.run(
        tools.ty.check("src/"),
        title=pyprefix("ty check"),
        command="ty check src/",
    )


@duty
def typos(ctx: Context) -> None:
    """Check the code with typos."""
    ctx.run(
        ["typos", "--config", ".typos.toml"],
        title=pyprefix("typos check"),
        command="typos --config .typos.toml",
    )


@duty(skip_if=CI, skip_reason="skip prek in CI environments")
def prek(ctx: Context) -> None:
    """Run prek hooks."""
    ctx.run(
        "SKIP=ty,pytest,ruff prek run --all-files",
        title=pyprefix("prek hooks"),
    )


@duty(pre=[ruff, ty, typos, prek], capture=CI)
def lint(ctx: Context) -> None:
    """Run all linting duties."""


@duty(capture=False)
def update(ctx: Context) -> None:
    """Update the project."""
    ctx.run(["uv", "lock", "--upgrade"], title="update uv lock")
    ctx.run(["uv", "sync"], title="sync uv environment")
    ctx.run(["prek", "autoupdate"], title="prek autoupdate", capture=CI)


def test_gate_name() -> str:
    """Name the test gate after the test inputs that git does not track.

    The settings object loads both config files at import, so a change to either one, or to the
    Python version, must run the tests again.

    Returns:
        str: Gate name, with a hash of the untracked inputs after the "@".
    """
    digest = hashlib.sha256(sys.version.encode())
    for config_path in (USER_CONFIG_PATH, PROJECT_ROOT_PATH / "dev-config.toml"):
        content = config_path.read_bytes() if config_path.exists() else b""
        digest.update(hashlib.sha256(content).digest())
    return f"test@{digest.hexdigest()[:12]}"


@duty()
def test(ctx: Context, *cli_args: str) -> None:
    """Test package and generate coverage reports."""
    pytest_command = [
        "pytest",
        "--config-file=pyproject.toml",
        "--color=yes",
        "--cov",
        "--cov-config=pyproject.toml",
        "--cov-report=xml",
        "--cov-report=term",
        # A subset of the tests cannot reach the coverage minimum
        *(("--cov-fail-under=0", *cli_args) if cli_args else ()),
        *PYTEST_PATHS,
    ]
    gate_command = [
        "gate-cache",
        f"--name={test_gate_name()}",
        *(f"--path={path}" for path in TEST_GATE_PATHS),
        "--junit=.cache/pytest.xml",
        "--",
    ]
    ctx.run(
        # Extra arguments can select a subset of the tests, which must not count as a full pass
        pytest_command if cli_args else [*gate_command, *pytest_command],
        title=pyprefix("Running tests"),
        capture=CI,
    )
