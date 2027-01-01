"""Test the hide and the unhide subcommands."""

import cappa
import pytest

from halper.halp import Halp
from halper.models import Command


def test_hide_command(capsys, populate_db, debug, mocker, tmp_path) -> None:
    """Verify that the hide and unhide CLI commands correctly toggle command visibility."""
    # Given: A command that exists in the database and is visible
    test_command = Command.get(1)
    assert not test_command.hidden

    # When: Hide the command using the CLI hide command
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["hide", "1"])

    # Then: Verify the command is now hidden in the database
    test_command = Command.get(1)
    assert test_command.hidden

    # When: Unhide the command using the CLI unhide command
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["unhide", "1"])

    # Then: Verify the command is visible again in the database
    test_command = Command.get(1)
    assert not test_command.hidden

    # Suppress CLI output to keep test output clean
    capsys.readouterr().out  # noqa: B018


@pytest.mark.parametrize("command_ids", [["1,2"], ["1,", "2"], ["1", "2"], ["1, 2,"]])
def test_hide_several_commands(populate_db, debug, command_ids) -> None:
    """Verify hide and unhide accept IDs separated by commas, spaces, or both."""
    hidden_before = {command.id for command in Command.select().where(Command.hidden)}

    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["hide", *command_ids])
    assert exc_info.value.code == 0
    hidden = {command.id for command in Command.select().where(Command.hidden)}
    assert hidden == hidden_before | {1, 2}

    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["unhide", *command_ids])
    assert exc_info.value.code == 0
    hidden = {command.id for command in Command.select().where(Command.hidden)}
    assert hidden == hidden_before


@pytest.mark.parametrize("command_ids", ["1,x", ","])
def test_hide_rejects_invalid_ids(populate_db, debug, command_ids) -> None:
    """Verify hide changes nothing when an ID is not a number or there is no ID."""
    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["hide", command_ids])

    assert exc_info.value.code == 1
    assert not Command.get_by_id(1).hidden
