"""Tests for the search subcommand."""

import re

import cappa
import httpx
import pytest

from halper.halp import Halp
from halper.utils import settings

# Saved from mankier.com for `ls -l`, with the description shortened
MANKIER_EXPLANATION = """
ls(1)
  list directory contents

  -l (-l)
    use a long listing format
                                                    https://www.mankier.com/1/ls

"""
MANKIER_DESCRIPTION_HTML = (
    "<section><h2>Description</h2><p>List information about the FILEs.</p></section>"
)


@pytest.fixture(autouse=True)
def mock_third_party_calls(mocker):
    """Replace mankier responses and tldr so tests use neither the internet nor installed binaries."""

    def respond(url: str, **_kwargs) -> httpx.Response:
        if "explain" in url:
            return httpx.Response(200, text=MANKIER_EXPLANATION)
        return httpx.Response(200, json={"html": MANKIER_DESCRIPTION_HTML})

    mocker.patch("halper.utils.mankier.httpx.get", side_effect=respond)
    mocker.patch("halper.cli.search.get_tldr_command", return_value=False)


def test_mankier_table(mock_config, capsys, populate_db, debug) -> None:
    """Verify that the mankier table explains a command that has options."""
    # Given: Default settings
    settings.update(mock_config())

    # When: Search for a command with an option
    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["search", "ls -l"])

    # Then: Display the description and explanation without the link footer
    output = capsys.readouterr().out
    assert exc_info.value.code == 0
    assert "List information about the FILEs." in output
    assert "use a long listing format" in output
    assert "https://www.mankier.com" not in output


def test_list_single_command(mock_config, capsys, populate_db, debug) -> None:
    """Verify that searching for an existing command displays its details."""
    # Given:  Default settings
    settings.update(mock_config())

    # When: Search for a specific command
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["search", "func2"])

    # Then: Display the command details with proper formatting
    output = capsys.readouterr().out
    assert re.search(r"Command: +func2", output)


def test_non_existent_command(mock_config, capsys, populate_db, debug, caplog) -> None:
    """Verify that searching for a non-existent command displays a clear error message."""
    # Given: Default settings
    settings.update(mock_config())

    # When: Search for a command that doesn't exist
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["search", "nonexistent"])

    # Then: Display "not found" message
    output = capsys.readouterr().err
    # debug(output)
    assert "No command found matching: nonexistent" in output


def test_regex_search(mock_config, capsys, populate_db, debug) -> None:
    """Verify that regex pattern matching finds and displays multiple matching commands."""
    # Given: Configure default settings for test environment
    settings.update(mock_config())

    # When: Search using regex pattern that matches multiple function names
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["search", "--regex", r"fu\w+"])

    # Then: Verify output contains details for all matched commands
    output = capsys.readouterr().out
    # debug(output)
    assert re.search(r"Command: +func2", output)
    assert re.search(r"Command: +func1", output)


def test_code_search(mock_config, capsys, populate_db, debug) -> None:
    """Verify that code search finds and displays matching commands."""
    # Given: Configure default settings for test environment
    settings.update(mock_config())

    # When: Search using code search
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["search", "-c", r"#this"])

    # Then: Verify output contains details for all matched commands
    output = capsys.readouterr().out
    # debug(output)
    assert not re.search(r"Command: +alias1", output)
    assert re.search(r"Command: +alias2", output)
    assert re.search(r"Command: +alias3", output)
    assert not re.search(r"Command: +alias4", output)


def test_hidden_command(mock_config, capsys, populate_db, debug) -> None:
    """Verify that code search with show_hidden flag only displays hidden commands."""
    # Given: Set up test database with mix of hidden and visible commands
    settings.update(mock_config())

    # When: Search code with show_hidden flag enabled
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["search", "-c", "-x", r"#this"])

    # Then: Only hidden commands matching the pattern should appear
    output = capsys.readouterr().out
    # debug(output)
    assert not re.search(r"Command: +alias1", output)
    assert not re.search(r"Command: +alias2", output)
    assert not re.search(r"Command: +alias3", output)
    assert re.search(r"Command: +alias4", output)


def test_search_requires_input() -> None:
    """Verify that searching without a search string exits with a usage error."""
    # When: Run search with no search string
    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["search"])

    # Then: Exit as a usage error
    assert exc_info.value.code == 2
