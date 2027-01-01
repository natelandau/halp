"""Test the parser module."""

import re

import pytest

from halper.constants import UNCATEGORIZED_NAME, CommandType
from halper.controllers import Parser
from halper.models import Category, File, ParsedCommand


def test_parser_instantiation(make_config, fixture_file) -> None:
    """Verify that Parser correctly initializes with a file path and creates a database record."""
    # Given: Create a test file
    test_file = fixture_file()

    # When: Instantiate a new Parser with the test file
    parser = Parser(path=test_file, config=make_config())

    # Then: Verify parser attributes are set correctly
    assert parser.path == test_file
    assert parser.path.exists()
    assert parser.regex_flags == re.IGNORECASE

    # And: Verify database record was created
    assert File.select().count() == 1
    assert parser.file == File.get()


@pytest.mark.parametrize(
    (
        "code_regex",
        "comment_regex",
        "command_name_regex",
        "path_regex",
        "cat_two_code_regex",
        "found_categories",
    ),
    [
        ("", "", "", "", "", []),
        ("ls -l", "", "", "", "", ["cat_1"]),
        ("", "text", "", "", "", ["cat_1"]),
        ("", "", "^ls$", "", "", ["cat_1"]),
        ("", "", "", "test_file", "", ["cat_1"]),
        ("ls -l", "", "", "", "ls -l", ["cat_1", "cat_2"]),
    ],
)
def test__categorize_command(
    make_config,
    fixture_file,
    code_regex,
    comment_regex,
    command_name_regex,
    path_regex,
    cat_two_code_regex,
    found_categories,
) -> None:
    """Verify that commands are correctly categorized based on regex pattern matches."""
    # Given: Create two categories with different regex patterns
    cat_1 = {
        "name": "cat_1",
        "code_regex": code_regex,
        "comment_regex": comment_regex,
        "command_name_regex": command_name_regex,
        "path_regex": path_regex,
        "description": "description text 1",
    }
    cat_2 = {
        "name": "cat_2",
        "code_regex": cat_two_code_regex,
        "comment_regex": "",
        "command_name_regex": "",
        "path_regex": "",
        "description": "description text 2",
    }
    Category.create(**cat_1)
    Category.create(**cat_2)

    # Given: Set up a command to test categorization
    command_to_parse = ParsedCommand(
        name="ls", code="ls -l", description="comment text", command_type=CommandType.ALIAS
    )

    # Given: Initialize parser with test file
    test_file = fixture_file()
    p = Parser(path=test_file, config=make_config())

    # When: Categorize the command
    result = p._categorize_command(command_to_parse)

    # Then: Verify command is assigned to correct categories based on regex matches
    # Commands with no matches should be uncategorized
    if len(found_categories) == 0:
        assert result == [Category.get(name=UNCATEGORIZED_NAME)]
    # Commands matching one pattern should be in one category
    if len(found_categories) == 1:
        assert result == [Category.get(name=found_categories[0])]
    # Commands matching multiple patterns should be in multiple categories
    if len(found_categories) == 2:
        assert result == [
            Category.get(name=found_categories[0]),
            Category.get(name=found_categories[1]),
        ]


@pytest.mark.parametrize(
    ("file_content", "expected"),
    [
        ("xxxxx", []),
        (
            "alias ls='ls -l'\n",
            [
                {
                    "code": "ls -l",
                    "command_type": CommandType.ALIAS,
                    "description": None,
                    "name": "ls",
                },
            ],
        ),
        ("alias _ls='ls -l'\n", []),
        (
            "alias existing='existing' # comment\n",
            [
                {
                    "code": "existing",
                    "command_type": CommandType.ALIAS,
                    "description": "comment",
                    "name": "existing",
                },
            ],
        ),
    ],
)
def test_parser_parse(make_config, fixture_file, file_content, expected):
    """Verify that Parser.parse() correctly extracts and categorizes commands from file content."""
    # Given: Set up test categories and file with command content
    # Create two categories - one that matches 'ls' commands and one empty category
    cat_1 = {
        "name": "cat_1",
        "code_regex": "ls",
        "comment_regex": "",
        "command_name_regex": "",
        "path_regex": "",
        "description": "description text 1",
    }
    cat_2 = {
        "name": "cat_2",
        "code_regex": "",
        "comment_regex": "",
        "command_name_regex": "",
        "path_regex": "",
        "description": "description text 2",
    }
    Category.create(**cat_1)
    Category.create(**cat_2)

    # Create test file with provided content and configure to ignore commands starting with '_'
    test_file = fixture_file(file_content)

    # When: Parse the file content
    p = Parser(path=test_file, config=make_config(command_name_ignore_regex="_"))
    result = p.parse()

    # Then: Verify parsed commands match expected output
    if not expected:
        # Files with no valid commands should return empty list
        assert result == expected
    else:
        # Valid commands should have correct metadata and be linked to file record
        assert result[0].code == expected[0]["code"]
        assert result[0].description == expected[0]["description"]
        assert result[0].name == expected[0]["name"]
        assert result[0].file == File.get(1)
        assert result[0].command_type == expected[0]["command_type"]


@pytest.mark.parametrize(
    ("file_content", "expected"),
    [
        pytest.param(
            "alias a='1'\naliases_dir=~/x\nalias b='2'\n",
            [("a", None), ("b", None)],
            id="variable that starts with a keyword",
        ),
        pytest.param(
            "alias a='1'\n# suffix\nalias -s txt=vim\nalias b='2'\n",
            [("a", None), ("b", None)],
            id="comment of an unreadable line is not given to the next command",
        ),
        pytest.param(
            "alias -s txt=vim\n# second\nalias b='2'\n",
            [("b", "second")],
            id="command after an unreadable line keeps its own comment",
        ),
        pytest.param(
            "in_subshell() (\n  echo hi\n)\nexport E='1'\n",
            [("E", None)],
            id="function in parentheses",
        ),
        pytest.param("alias a='1'\necho hi", [("a", None)], id="no newline after the last line"),
        pytest.param("alias a='1'\n  ", [("a", None)], id="only spaces on the last line"),
        pytest.param("alias a='1'\nalias", [("a", None)], id="unreadable last line"),
    ],
)
def test_parser_parse_unreadable_line(make_config, fixture_file, file_content, expected) -> None:
    """Verify a line that cannot be read does not hide the other commands in its file."""
    parser = Parser(path=fixture_file(file_content), config=make_config())

    commands = parser.parse()

    assert [(command.name, command.description) for command in commands] == expected
