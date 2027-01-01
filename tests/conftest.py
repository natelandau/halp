# type: ignore
"""Fixtures for testing."""

import atexit
import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from textwrap import dedent

import pytest
from peewee import SqliteDatabase

# halper reads the home and XDG folders once, at import. Redirect them first, so that code which
# escapes a test's own patches still cannot reach the files of the person who runs the tests.
if "halper" in sys.modules:
    msg = "halper was imported before tests/conftest.py could redirect the home folder"
    raise RuntimeError(msg)

_sandbox = tempfile.TemporaryDirectory(prefix="halp-tests-")
atexit.register(_sandbox.cleanup)
_sandbox_home = Path(_sandbox.name).resolve()
os.environ["HOME"] = str(_sandbox_home)
for _variable, _folder in {
    "XDG_CONFIG_HOME": ".config",
    "XDG_DATA_HOME": ".local/share",
    "XDG_STATE_HOME": ".local/state",
    "XDG_CACHE_HOME": ".cache",
}.items():
    os.environ[_variable] = str(_sandbox_home / _folder)

from halper.config import Config
from halper.constants import CommentPlacement
from halper.models import (
    Category,
    Command,
    CommandCategory,
    File,
    TempCategory,
    TempCommand,
    TempCommandCategory,
    TempFile,
)
from halper.utils.database import HalpInfo


@pytest.fixture
def fixture_file(tmp_path: Path) -> Callable[[str], Path]:
    """Create a fixture that provides a function for generating test files with custom content.

    Create a reusable test file generator that writes provided text content to a temporary file. This fixture is useful for testing file parsing, reading, and processing functionality without creating permanent files on disk. The temporary file is automatically cleaned up after each test.

    Args:
        tmp_path (Path): Pytest fixture providing a temporary directory path

    Returns:
        Callable[[str], Path]: A function that accepts a text string and returns the path
            to the created temporary file. The function has signature:
        text (str, optional): Content to write to the file. Defaults to "sample text".

    Example:
        def test_file_parser(fixture_file):
            test_file = fixture_file("alias ls='ls -la'")
            parser = Parser(test_file)
            assert parser.parse() is not None
    """

    def _method(text: str = "sample text") -> Path:
        """Create a temporary file with the provided text content and return its path.

        Create a file in a temporary directory and write the given text content to it. This is useful for testing file operations without creating permanent files on disk. The file will be automatically cleaned up after the test completes.

        Args:
            text (str): The content to write to the temporary file. Defaults to "sample text".

        Returns:
            Path: The path to the created temporary file.
        """
        test_file = tmp_path / "test_file"
        test_file.write_text(text)

        return test_file

    return _method


@pytest.fixture
def populate_db():
    """Create test database fixtures and clean up after test execution.

    Create a populated test database with sample commands, categories and relationships for testing.

    This fixture uses pytest's yield fixture pattern to clean up the database after each test, ensuring tests start with a clean state. Use this fixture in tests that need to query or manipulate a populated database.

    Yields:
        None: This fixture yields control to the test and cleans up afterwards
    """
    # First, clear existing data
    Category.delete().execute()
    File.delete().execute()
    Command.delete().execute()
    CommandCategory.delete().execute()

    # Then, create new data
    file = File.create(name="test", path="test")
    cat1 = Category.create(name="cat1")
    cat2 = Category.create(name="cat2")

    alias1 = Command.create(
        name="alias1",
        code="alias='alias1 #one' ",
        description="alias1 description",
        command_type="alias",
        file=file,
    )
    CommandCategory.create(command=alias1, category=cat1)

    alias2 = Command.create(
        name="alias2",
        code="alias='alias2 #this is the second' ",
        description="alias2 description",
        command_type="alias",
        file=file,
    )
    CommandCategory.create(command=alias2, category=cat1)

    alias3 = Command.create(
        name="alias3",
        code="alias='alias3' #this is the third alias",
        description="alias3 description",
        command_type="alias",
        file=file,
    )
    CommandCategory.create(command=alias3, category=cat2)

    alias3 = Command.create(
        name="alias4",
        code="alias='alias4' #this is the fourth alias",
        description="alias4",
        command_type="alias",
        hidden=True,
        file=file,
    )
    CommandCategory.create(command=alias3, category=cat2)

    func1 = Command.create(
        name="func1", code="func1", description="func1", command_type="function", file=file
    )
    CommandCategory.create(command=func1, category=cat1)

    func2 = Command.create(
        name="func2", code="func2", description="func2", command_type="function", file=file
    )
    CommandCategory.create(command=func2, category=cat2)

    export1 = Command.create(
        name="export1", code="export1", description="export1", command_type="export", file=file
    )
    CommandCategory.create(command=export1, category=cat2)

    export2 = Command.create(
        name="export2", code="export2", description="export2", command_type="export", file=file
    )
    CommandCategory.create(command=export2, category=cat2)

    yield  # Allow the test to run

    # Clean up after the test
    Category.delete().execute()
    File.delete().execute()
    Command.delete().execute()
    CommandCategory.delete().execute()


@pytest.fixture(autouse=True)
def mock_db(request) -> SqliteDatabase | None:
    """Create and manage an isolated in-memory SQLite test database.

    Create a temporary SQLite database in memory that automatically resets between test runs. This fixture provides a clean, isolated database environment for each test to prevent test pollution and avoid modifying the production database.

    The database is configured with:
    - SQLite regexp function enabled for pattern matching
    - Core models pre-bound but with foreign key and backref binding disabled
    - Automatic table creation for all required models
    - Full cleanup after each test

    This fixture is essential for testing database operations as it:
    - Ensures consistent starting state for each test
    - Prevents tests from interfering with each other
    - Avoids any disk I/O by using in-memory storage
    - Handles all setup and teardown automatically

    Args:
        request (pytest.FixtureRequest): Pytest fixture request object to check for no_db marker

    Yields:
        SqliteDatabase | None: Configured database connection with tables:
            - Category: Store command categories
            - Command: Store shell commands
            - CommandCategory: Map commands to categories
            - File: Track source files
            - HalpInfo: Store version information

    Example:
        def test_db_operation(mock_db):
            # Database starts clean for each test
            Category.create(name="test")
            assert Category.select().count() == 1
            # Database is automatically reset after test

    Note:
        Skip this fixture by marking tests with @pytest.mark.no_db() when database
        access is not needed.
    """
    if "no_db" in request.keywords:
        # when '@pytest.mark.no_db()' is called, this fixture will not run
        yield
    else:
        models = [
            Category,
            Command,
            CommandCategory,
            File,
            HalpInfo,
            TempCategory,
            TempCommand,
            TempCommandCategory,
            TempFile,
        ]

        db = SqliteDatabase(":memory:", regexp_function=True)
        # Give the models back to the shared connection, so no_db tests never reach this database
        with db.bind_ctx(models, bind_refs=False, bind_backrefs=False):
            db.connect()
            db.create_tables(models)

            yield db

        db.close()


@pytest.fixture
def make_config(tmp_path: Path) -> Callable[..., Config]:
    """Return a function that builds settings in memory, for code that takes them as an argument."""

    def _make(**overrides: object) -> Config:
        """Build the settings, with `overrides` in place of the defaults."""
        defaults = {
            "file_globs": (),
            "file_exclude_regex": "",
            "command_name_ignore_regex": "",
            "comment_placement": CommentPlacement.BEST,
            "categories": (),
            "db_path": tmp_path / "halp.sqlite",
        }
        return Config(**(defaults | overrides))

    return _make


@pytest.fixture
def mock_files(tmp_path) -> Path:
    """Create a temporary directory structure with mock shell script files for testing.

    Create a standardized test environment with shell script files containing aliases, functions and exports in different comment styles. This fixture helps test the command parser's ability to handle various shell constructs and comment placements.

    The created structure:
        root/
        ├── dir1/
        │   └── aliases.sh    # Contains alias definitions
        ├── dir2/
        │   └── functions.sh  # Contains shell functions
        └── exports.sh        # Contains export statements

    Args:
        tmp_path (Path): Pytest fixture providing a temporary directory path

    Returns:
        Path: Path to the root directory containing the mock file structure
    """
    root_dir = tmp_path / "root"
    root_dir.mkdir()
    dir1 = root_dir / "dir1"
    dir1.mkdir()
    dir2 = root_dir / "dir2"
    dir2.mkdir()

    file1_text = dedent("""
        alias no_comment='echo "Hello, No Comment!"'
        alias inline='echo "Hello, Inline!"' # inline comment

        # above comment
        alias above='echo "Hello, Above!"'
    """)

    (dir1 / "aliases.sh").write_text(file1_text)

    file2_text = dedent("""
        func_no_comment() {
            echo "Hello, no comment!"
        }

        # above comment
        func_above() {
            echo "Hello, Above!"
        }

        func_inline() {
            # inline comment
            echo "Hello, Inline!"
        }
    """)
    (dir2 / "functions.sh").write_text(file2_text)

    file3_text = dedent("""
        export NO_COMMENT="Hello, No Comment!"

        # above comment
        export ABOVE="Hello, Above!"

        export INLINE="Hello, Inline!" # inline comment
    """)
    (root_dir / "exports.sh").write_text(file3_text)

    return root_dir
