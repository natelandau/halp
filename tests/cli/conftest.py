"""Fixtures for the CLI tests."""

import pytest


@pytest.fixture(autouse=True)
def mock_user_config_path(mocker, tmp_path) -> None:
    """Point subcommands at an empty config file so tests never depend on the user's own."""
    path_to_config = tmp_path / "existing_config.toml"
    path_to_config.touch()
    mocker.patch("halper.cli.helpers.USER_CONFIG_PATH", path_to_config)
