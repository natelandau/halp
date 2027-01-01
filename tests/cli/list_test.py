"""Test the list subcommand."""

import re

import cappa
import pytest

from halper.cli.helpers import NO_INDEXED_COMMANDS_MESSAGE
from halper.cli.list import NO_CATEGORY_FOUND_MESSAGE
from halper.halp import Halp
from halper.models import Category, Command, CommandCategory, File
from halper.views.list import CATEGORY_HEADER, COMMAND_COUNT_HEADER


def test_list_default(capsys, populate_db, debug) -> None:
    """Verify that list command displays all non-hidden commands with default formatting."""
    # When: Execute list command without flags
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list"])

    # Then: Verify output shows expected non-hidden commands with default columns
    output = capsys.readouterr().out
    assert "7 commands" in output
    assert "alias2 description" in output
    assert CATEGORY_HEADER in output
    assert "Type" not in output
    assert "File" not in output
    assert "ID" not in output
    assert "Alias" not in output


def test_list_short(capsys, populate_db, debug) -> None:
    """Verify that list command displays minimal output in short format."""
    # When: Execute list command with short flag
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list", "--short"])

    # Then: Verify output shows only command names without additional details
    output = capsys.readouterr().out
    assert "7 commands" in output
    assert "alias2 description" not in output
    assert CATEGORY_HEADER not in output
    assert "Type" not in output
    assert "File" not in output
    assert "ID" not in output
    assert "Alias" not in output


def test_list_default_full(capsys, populate_db, debug) -> None:
    """Verify that list command displays all available columns in full format."""
    # When: Execute list command with full flag
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list", "--full"])

    # Then: Verify output includes all possible columns
    output = capsys.readouterr().out
    assert "7 commands" in output
    assert "alias2 description" in output
    assert CATEGORY_HEADER in output
    assert "Type" in output
    assert "File" in output
    assert "ID" in output
    assert "Alias" in output


def test_list_hidden_commands(capsys, populate_db, debug) -> None:
    """Verify that list command displays only hidden commands when requested."""
    # When: Execute list command with hidden flag
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list", "--hidden"])

    # Then: Verify output shows only hidden commands
    output = capsys.readouterr().out
    assert "1 command" in output
    assert "alias4" in output


def test_list_no_commands(capsys, debug) -> None:
    """Verify that list command handles empty database gracefully."""
    # When: Execute list command
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list"])

    # Then: Verify appropriate message is displayed
    output = capsys.readouterr().err
    assert NO_INDEXED_COMMANDS_MESSAGE in output


def test_list_category_not_found(capsys, populate_db, debug) -> None:
    """Verify that list command handles non-existent category searches appropriately."""
    # When: Search for non-existent category
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list", "category1"])

    # Then: Verify error message is displayed
    output = capsys.readouterr().err
    assert NO_CATEGORY_FOUND_MESSAGE.format(category="category1") in output


def test_list_single_category(capsys, populate_db, debug) -> None:
    """Verify that list command filters commands by exact category match."""
    # When: Search for specific category
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list", "cat1"])

    # Then: Verify output shows only commands from specified category
    output = capsys.readouterr().out
    assert re.search(r"Command +Description", output)
    assert "alias1" in output
    assert "alias1 description" in output
    assert "3 commands" in output
    assert "cat1" in output
    assert "cat2" not in output


def test_list_single_category_short(capsys, populate_db, debug) -> None:
    """Verify that list command displays commands in short format when filtering by exact category match."""
    # When: List commands from category 'cat1' in short format
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list", "--short", "cat1"])

    # Then: Verify output shows only command names without descriptions
    output = capsys.readouterr().out
    assert not re.search(r"Command +Description", output)  # No header row in short format
    assert "alias1" in output  # Command name is shown
    assert "alias1 description" not in output  # Description is omitted
    assert "3 cat1 commands" in output  # Shows count and category
    assert "cat2" not in output  # Other categories are filtered out


def test_list_multiple_category(capsys, populate_db, debug) -> None:
    """Verify that list command filters commands by partial category match."""
    # When: Search with partial category name
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list", "cat"])

    # Then: Verify output shows commands from all matching categories
    output = capsys.readouterr().out
    assert re.search(r"Command +Description", output)
    assert "alias1" in output
    assert "alias3" in output
    assert "3 commands" in output
    assert "4 commands" in output
    assert "cat1" in output
    assert "cat2" in output


def test_list_categories(capsys, populate_db, debug) -> None:
    """Verify that list command displays category summary statistics."""
    # When: Request category listing
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list", "--cats"])

    # Then: Verify output shows categories with command counts
    output = capsys.readouterr().out
    assert re.search(rf"{CATEGORY_HEADER} +{COMMAND_COUNT_HEADER}", output)
    assert re.search(r"cat1 +3", output)
    assert re.search(r"cat2 +4", output)


def test_list_hidden_commands_in_category(capsys, populate_db, debug) -> None:
    """Verify that hidden commands are displayed when filtering by category."""
    # When: List hidden commands across matching categories
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list", "--hidden", "cat"])

    # Then: Verify output shows the hidden command and no empty tables
    output = capsys.readouterr().out
    assert "alias4" in output
    assert "None" not in output


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (["list", "tools"], ["tools[one]", "uses [/tmp]", "run[two]", "if [ -f x ] or [three]"]),
        (["list", "--full"], ["run[two]", "tools[one]", "if [ -f x ] or [three]", "a[four].sh"]),
        (["list", "tools", "--short"], ["tools[one]", "run[two]"]),
        (["list", "--list-categories"], ["tools[one]"]),
        (
            ["search", "run[two]"],
            ["run[two]", "tools[one]", "if [ -f x ] or [three]", "/d[five]/a[four].sh"],
        ),
    ],
)
def test_square_brackets_are_shown(capsys, mocker, debug, arguments, expected) -> None:
    """Verify text with square brackets is shown as written."""
    mocker.patch("halper.cli.search.get_tldr_command", return_value=False)
    category = Category.create(name="tools[one]", description="uses [/tmp]")
    command = Command.create(
        name="run[two]",
        code="ls",
        description="if [ -f x ] or [three]",
        command_type="ALIAS",
        file=File.create(name="a[four].sh", path="/d[five]/a[four].sh"),
    )
    CommandCategory.create(command=command, category=category)

    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=arguments)

    output = capsys.readouterr().out
    assert exc_info.value.code == 0
    assert [text for text in expected if text not in output] == []
    assert "\\" not in output
