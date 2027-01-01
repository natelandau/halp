"""Test the connection between the models and the database file."""

import sqlite3
from contextlib import closing

import pytest

from halper.utils import init_database  # isort: skip
from halper.models import Category, File
from halper.models.connection import database_proxy


@pytest.mark.no_db
def test_init_database_connects_every_model(tmp_path) -> None:
    """Verify init_database stores rows from every model in the file it is given."""
    # Given: A database path in a folder that does not exist
    db_path = tmp_path / "new folder" / "halp.sqlite"

    # When: Connect the database and add rows
    init_database(current_version="1.2.3", db_path=db_path)
    Category.create(name="git")
    File.create(name="a.sh", path="/a.sh")
    database_proxy.close()

    # Then: The file holds the rows
    with closing(sqlite3.connect(db_path)) as connection:
        assert connection.execute("select name from category").fetchall() == [("git",)]
        assert connection.execute("select name from file").fetchall() == [("a.sh",)]
        assert connection.execute("select version from halpinfo").fetchall() == [("1.2.3",)]
