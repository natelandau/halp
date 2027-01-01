"""Test the index subcommand."""

import re

import cappa
import pytest

from halper.constants import UNCATEGORIZED_NAME
from halper.controllers.indexer import NO_FILES_FOUND_MESSAGE
from halper.halp import Halp
from halper.models import Category, Command, CommandCategory, File
from halper.models.connection import database_proxy
from halper.views.indexer import (
    CATEGORIES_INDEXED_LABEL,
    COMMANDS_INDEXED_IN_LABEL,
    COMMANDS_INDEXED_LABEL,
    FILES_FOUND_LABEL,
    NO_CATEGORIES_FOUND_LABEL,
)

STUB_CATEGORIES = {
    "code_regex": {
        "code_regex": "inline",
        "command_name_regex": "",
        "comment_regex": "",
        "description": "Inline category description",
        "name": "code_regex",
        "path_regex": "",
    },
    "command_name_regex": {
        "code_regex": "",
        "command_name_regex": "inline",
        "comment_regex": "",
        "description": "Inline category description",
        "name": "command_name_regex",
        "path_regex": "",
    },
    "comment_regex": {
        "code_regex": "",
        "command_name_regex": "",
        "comment_regex": "inline",
        "description": "Inline category description",
        "name": "comment_regex",
        "path_regex": "",
    },
    "path_regex": {
        "code_regex": "",
        "command_name_regex": "",
        "comment_regex": "",
        "description": "Inline category description",
        "name": "path_regex",
        "path_regex": "dir2",
    },
}


def test_index_no_matching_files(mock_files, write_user_config, capsys, debug) -> None:
    """Verify that index command handles missing files gracefully."""
    # Given: Configure test environment with non-existent file pattern
    write_user_config(file_globs=[f"{mock_files}/**/*.txt"])

    # When: Execute index command
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["index"])

    # Then: Verify error message and empty database state
    _, stderr = capsys.readouterr()
    assert NO_FILES_FOUND_MESSAGE in stderr
    assert File.select().count() == 0
    assert Category.select().count() == 0
    assert Command.select().count() == 0


def test_index_no_categories(mock_files, write_user_config, capsys, debug) -> None:
    """Verify that index command displays all non-hidden commands with default formatting."""
    # Given: Configure test environment with populated database
    write_user_config(file_globs=[f"{mock_files}/**/*.sh"])

    # When: Execute index command without flags
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["index"])

    # Then: Verify output shows all non-hidden commands
    output = capsys.readouterr().out
    assert f"3 {FILES_FOUND_LABEL}" in output
    assert f"9 {COMMANDS_INDEXED_LABEL}" in output
    assert NO_CATEGORIES_FOUND_LABEL in output

    assert File.select().count() == 3
    assert Category.select().count() == 1
    assert Command.select().count() == 9

    inline_alias_command = Command.get(Command.name == "inline")
    assert inline_alias_command.name == "inline"
    assert inline_alias_command.description == "inline comment"
    assert inline_alias_command.command_type == "ALIAS"
    assert inline_alias_command.code == 'echo "Hello, Inline!"'


def test_index_with_categories(mock_files, write_user_config, capsys, debug) -> None:
    """Verify that index command correctly categorizes commands and displays category statistics."""
    # Given: Configure test environment with categories and shell script files
    write_user_config(file_globs=[f"{mock_files}/**/*.sh"], categories=STUB_CATEGORIES)

    # When: Index all commands
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["index"])

    # Then: Verify correct number of files, commands and categories were indexed
    output = capsys.readouterr().out
    assert f"3 {FILES_FOUND_LABEL}" in output
    assert f"9 {COMMANDS_INDEXED_LABEL}" in output
    assert f"4 {CATEGORIES_INDEXED_LABEL}" in output
    assert f"3 {COMMANDS_INDEXED_IN_LABEL}" not in output

    # Verify database tables contain expected record counts
    assert File.select().count() == 3
    assert Category.select().count() == 5  # 4 defined categories + 1 uncategorized
    assert Command.select().count() == 9

    # Verify sample command was indexed with correct metadata
    inline_alias_command = Command.get(Command.name == "inline")
    assert inline_alias_command.name == "inline"
    assert inline_alias_command.description == "inline comment"
    assert inline_alias_command.command_type == "ALIAS"
    assert inline_alias_command.code == 'echo "Hello, Inline!"'

    # When: List all categories
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list", "--cats"])

    # Then: Verify each category shows correct command count
    output = capsys.readouterr().out
    assert re.search(r"code_regex +3", output)
    assert re.search(r"command_name_regex +3", output)
    assert re.search(r"comment_regex +3", output)
    assert re.search(r"path_regex +3", output)
    assert re.search(rf"{UNCATEGORIZED_NAME} +4", output)


def test_index_with_categories_verbose(mock_files, write_user_config, capsys, debug) -> None:
    """Verify that index command correctly categorizes commands and displays category statistics."""
    # Given: Configure test environment with categories and shell script files
    write_user_config(file_globs=[f"{mock_files}/**/*.sh"], categories=STUB_CATEGORIES)

    # When: Index all commands
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["-v", "index"])

    # Then: Verify correct number of files, commands and categories were indexed
    output = capsys.readouterr().out
    debug(output)
    assert f"3 {FILES_FOUND_LABEL}" in output
    assert f"9 {COMMANDS_INDEXED_LABEL}" in output
    assert f"4 {CATEGORIES_INDEXED_LABEL}" in output
    assert f"3 {COMMANDS_INDEXED_IN_LABEL}" in output

    # Verify database tables contain expected record counts
    assert File.select().count() == 3
    assert Category.select().count() == 5  # 4 defined categories + 1 uncategorized
    assert Command.select().count() == 9

    # Verify sample command was indexed with correct metadata
    inline_alias_command = Command.get(Command.name == "inline")
    assert inline_alias_command.name == "inline"
    assert inline_alias_command.description == "inline comment"
    assert inline_alias_command.command_type == "ALIAS"
    assert inline_alias_command.code == 'echo "Hello, Inline!"'

    # When: List all categories
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["list", "--cats"])

    # Then: Verify each category shows correct command count
    output = capsys.readouterr().out
    assert re.search(r"code_regex +3", output)
    assert re.search(r"command_name_regex +3", output)
    assert re.search(r"comment_regex +3", output)
    assert re.search(r"path_regex +3", output)
    assert re.search(rf"{UNCATEGORIZED_NAME} +4", output)


def test_index_with_rebuild(mock_files, write_user_config, capsys, debug) -> None:
    """Verify that rebuild flag resets hidden state of all commands."""
    # Given: Configure test environment and index initial commands
    write_user_config(file_globs=[f"{mock_files}/**/*.sh"])
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["index"])

    # Then: Verify initial database state
    assert File.select().count() == 3
    assert Category.select().count() == 1
    assert Command.select().count() == 9
    assert Command.select().where(Command.hidden == False).count() == 9
    assert Command.select().where(Command.hidden == True).count() == 0
    assert Command.select().where(Command.has_custom_description == False).count() == 9
    assert Command.select().where(Command.has_custom_description == True).count() == 0

    # When: Hide a command and re-index without rebuild
    c1 = Command.get(1)
    c1.hidden = True
    c1.save()

    c2 = Command.get(2)
    c2.has_custom_description = True
    c2.description = "Custom description"
    c2.save()

    c3 = Command.get(3)
    c3.has_custom_description = True
    c3.description = "Custom description"
    c3.hidden = True
    c3.save()

    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["index"])

    # Then: Verify hidden command persists
    assert Command.select().where(Command.hidden == False).count() == 7
    assert Command.select().where(Command.hidden == True).count() == 2
    assert Command.select().where(Command.has_custom_description == False).count() == 7
    assert Command.select().where(Command.has_custom_description == True).count() == 2

    # When: Re-index with rebuild flag
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["index", "--rebuild"])

    # Then: Verify rebuild resets all commands to visible
    assert Command.select().where(Command.hidden == False).count() == 9
    assert Command.select().where(Command.hidden == True).count() == 0
    assert Command.select().where(Command.has_custom_description == True).count() == 0

    capsys.readouterr().out  # Only here to suppress output  # noqa: B018


def test_index_category_with_one_regex(mock_files, write_user_config) -> None:
    """Verify a category needs only a name and one regex."""
    write_user_config(
        file_globs=[f"{mock_files}/**/*.sh"],
        categories={"greet": {"name": "greet", "code_regex": "Hello"}},
    )

    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["index"])

    assert exc_info.value.code == 0
    assert Category.get(Category.name == "greet").commands.count() == 9


def test_index_keeps_hidden_command_when_file_order_changes(tmp_path, write_user_config) -> None:
    """Verify a hidden command stays hidden when another file is indexed before its file."""
    # Given: A hidden command, and the same command still visible in a second file
    first, second, added = (tmp_path / name for name in ("first.sh", "second.sh", "added.sh"))
    for file in (first, second, added):
        file.write_text("alias greet='echo hi' # greeting\n")
    write_user_config(file_globs=[str(first), str(second)])
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["index"])
    command = Command.select().join(File).where(File.path == str(first.resolve())).get()
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["hide", str(command.id)])

    # When: A new file comes first in the index
    write_user_config(file_globs=[str(added), str(first), str(second)])
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["index"])

    # Then: Only the command from the original file is hidden
    hidden = Command.select().where(Command.hidden == True)
    assert [command.file.path for command in hidden] == [str(first.resolve())]


def test_index_keeps_custom_category_on_command_from_same_file(tmp_path, write_user_config) -> None:
    """Verify a custom category stays with its command when another file has the same command."""
    # Given: The same command in two files, with a custom category on the second
    first, second = (tmp_path / name for name in ("first.sh", "second.sh"))
    for file in (first, second):
        file.write_text("alias greet='echo hi' # greeting\n")
    write_user_config(
        file_globs=[str(first), str(second)], categories={"social": {"name": "social"}}
    )
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["index"])
    command = Command.select().join(File).where(File.path == str(second.resolve())).get()
    CommandCategory.delete().where(CommandCategory.command == command).execute()
    social = Category.get(Category.name == "social")
    CommandCategory.create(command=command, category=social, is_custom=True)

    # When: The files are indexed again
    with pytest.raises(cappa.Exit):
        cappa.invoke(obj=Halp, argv=["index"])

    # Then: Only the command from the second file has the custom category
    social = Category.get(Category.name == "social")
    assert [link.command.file.path for link in social.commands] == [str(second.resolve())]


def _run_halp_on_disk(*argv: str) -> int | str | None:
    """Run halp against its database file, as a separate process does, and return the exit code."""
    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=list(argv))
    database_proxy.close()
    return exc_info.value.code


@pytest.mark.no_db
@pytest.mark.parametrize("arguments", [["index"], ["index", "--rebuild"]])
def test_index_keeps_previous_index_when_no_files_match(
    tmp_path, write_user_config, capsys, arguments
) -> None:
    """Verify an index run that finds no files leaves commands and hidden flags unchanged."""
    # Given: An index with a hidden command
    dotfile = tmp_path / "aliases.sh"
    dotfile.write_text("alias greet='echo hi' # greeting\n")
    write_user_config(file_globs=[str(dotfile)])
    _run_halp_on_disk("index")
    _run_halp_on_disk("hide", "1")

    # When: The file is missing for one run, then returns
    dotfile.rename(tmp_path / "moved.sh")
    failed_run_code = _run_halp_on_disk(*arguments)
    capsys.readouterr()
    hidden_after_failure = _run_halp_on_disk("list", "--hidden"), capsys.readouterr().out
    (tmp_path / "moved.sh").rename(dotfile)
    _run_halp_on_disk("index")
    capsys.readouterr()
    hidden_after_return = _run_halp_on_disk("list", "--hidden"), capsys.readouterr().out

    # Then: The command stays listed as hidden throughout
    assert failed_run_code == 1
    for code, output in (hidden_after_failure, hidden_after_return):
        assert code == 0
        assert "greet" in output


def test_index_reads_file_that_is_not_utf8(tmp_path, write_user_config, capsys) -> None:
    """Verify a file with invalid UTF-8 is indexed, with a warning that names it."""
    dotfile = tmp_path / "latin1.sh"
    dotfile.write_bytes("alias brew='make coffee' # café\n".encode("latin-1"))
    write_user_config(file_globs=[str(dotfile)])

    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["index"])

    assert exc_info.value.code == 0
    assert Command.get().code == "make coffee"
    assert dotfile.name in capsys.readouterr().err.replace("\n", "")


def test_index_reports_file_beside_home_folder(
    tmp_path, write_user_config, monkeypatch, capsys
) -> None:
    """Verify a folder whose name starts with the home folder's name is not taken for it."""
    monkeypatch.setenv("HOME", str(tmp_path / "nate"))
    # Wide enough to show a long temporary path in full
    monkeypatch.setenv("COLUMNS", "400")
    folder = tmp_path / "nate2"
    folder.mkdir()
    (folder / "a.sh").write_text("echo hi\n")
    write_user_config(file_globs=[f"{folder}/*.sh"])

    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["index"])

    output = capsys.readouterr().out
    assert exc_info.value.code == 0
    assert str(folder / "a.sh") in output
    assert "~" not in output


def test_index_adds_file_once_when_symlink_also_matches(tmp_path, write_user_config) -> None:
    """Verify a file's commands are indexed once when its path and a symlink to it both match."""
    dotfile = tmp_path / "aliases.sh"
    dotfile.write_text("alias brew='make coffee'\n")
    symlink = tmp_path / "link.sh"
    symlink.symlink_to(dotfile)
    write_user_config(file_globs=[str(symlink), str(dotfile)])

    with pytest.raises(cappa.Exit) as exc_info:
        cappa.invoke(obj=Halp, argv=["index"])

    assert exc_info.value.code == 0
    assert [command.name for command in Command.select()] == ["brew"]
    assert [file.path for file in File.select()] == [str(dotfile.resolve())]
