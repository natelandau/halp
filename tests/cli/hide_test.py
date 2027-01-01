"""Test the hide and the unhide subcommands."""

import cappa
import pytest

from halper.halp import Halp
from halper.models import Command
from halper.utils import settings


def test_hide_command(mock_config, capsys, populate_db, debug, mocker, tmp_path) -> None:
    """Verify that the hide and unhide CLI commands correctly toggle command visibility."""
    # Given: A command that exists in the database and is visible
    test_command = Command.get(1)
    assert not test_command.hidden

    # When: Hide the command using the CLI hide command
    settings.update(mock_config())
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["hide", "1"])

    # Then: Verify the command is now hidden in the database
    test_command = Command.get(1)
    assert test_command.hidden

    # When: Unhide the command using the CLI unhide command
    settings.update(mock_config())
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["unhide", "1"])

    # Then: Verify the command is visible again in the database
    test_command = Command.get(1)
    assert not test_command.hidden

    # Suppress CLI output to keep test output clean
    capsys.readouterr().out  # noqa: B018
