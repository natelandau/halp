"""Tests for the halp command."""

import cappa
import pytest

from halper import constants
from halper.cli.helpers import NO_CONFIG_FILE_MESSAGE
from halper.halp import Halp


@pytest.mark.no_db
def test_halp_help(capsys, debug) -> None:
    """Verify that the help flag displays proper usage information and available subcommands."""
    # Given: A CLI runner instance
    # When: Request help documentation with -h flag
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["-h"])

    # Then: Display usage instructions and subcommands
    output = capsys.readouterr().out
    assert "Usage: halp [-v]" in output
    assert "Subcommands" in output


def test_invalid_config_stops_a_command(write_user_config, capsys) -> None:
    """Verify a command stops and reports every invalid setting."""
    write_user_config(comment_placement="sideways", file_exclude_regex="[")

    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["list"])

    stderr = capsys.readouterr().err
    assert exc_info.value.code == 1
    assert "comment_placement" in stderr
    assert "file_exclude_regex" in stderr


def test_misspelled_setting_warns_and_continues(write_user_config, populate_db, capsys) -> None:
    """Verify a command reports a misspelled setting and still runs."""
    write_user_config(file_glob=["/x"])

    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["list"])

    captured = capsys.readouterr()
    assert exc_info.value.code == 0
    assert "file_globs" in captured.err
    assert "7 commands" in captured.out


def test_missing_config_stops_a_command(capsys) -> None:
    """Verify a command that needs the config file says how to create one."""
    constants.USER_CONFIG_PATH.unlink()

    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["list"])

    assert exc_info.value.code == 1
    assert NO_CONFIG_FILE_MESSAGE in capsys.readouterr().err
