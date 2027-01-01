"""Fixtures for the CLI tests."""

import json
import os
from collections.abc import Callable
from pathlib import Path

import pytest

from halper import constants


def _render_toml(settings: dict[str, object]) -> str:
    """Render settings as TOML. JSON strings and lists of strings are valid TOML values."""
    categories = settings.pop("categories", {})
    lines = [f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in settings.items()]
    for category_key, category in categories.items():
        lines.append(f"[categories.{category_key}]")
        lines.extend(
            f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in category.items()
        )
    return "\n".join(lines) + "\n"


@pytest.fixture
def write_user_config() -> Callable[..., Path]:
    """Return a function that replaces the user config file with the given settings."""

    def _write(**settings: object) -> Path:
        """Write `settings` to the user config file, which has no globs unless they are given."""
        constants.USER_CONFIG_PATH.write_text(_render_toml({"file_globs": [], **settings}))
        return constants.USER_CONFIG_PATH

    return _write


@pytest.fixture(autouse=True)
def isolated_settings(mocker, monkeypatch, tmp_path, write_user_config) -> None:
    """Give each test its own config file and database path, apart from the user's own."""
    mocker.patch("halper.constants.USER_CONFIG_PATH", tmp_path / "user_config.toml")
    mocker.patch("halper.constants.DEV_CONFIG_PATH", tmp_path / "dev-config.toml")
    mocker.patch("halper.constants.DB_PATH", tmp_path / "halp.sqlite")
    for variable in [name for name in os.environ if name.startswith("HALP_")]:
        monkeypatch.delenv(variable)
    write_user_config()
