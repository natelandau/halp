"""Database utilities for the Halper application."""

import os
from pathlib import Path

from nclutils import pp
from peewee import Model, PeeweeException, SqliteDatabase, TextField

from halper.models import Category, Command, CommandCategory, File
from halper.models.connection import BaseModel, database_proxy

from .errors import AppDirectoryError


class HalpInfo(BaseModel):
    """HALP info model.

    Store the current application version in the database, to check for database compatibility and migrations.
    """

    version = TextField()


def init_database(*, current_version: str, db_path: Path) -> None:
    """Initialize and configure the SQLite database for storing command data.

    Create database tables for storing commands, categories, files and version info. Register a case-sensitive regex function for searches.

    Store the current application version in the database so it can be used to check for database compatibility and migrations.

    Args:
        current_version (str): The version string to store in the database
        db_path (Path): The database file. It is created if it does not exist, with its parent folder

    Raises:
        AppDirectoryError: If write permissions are not available for the database directory
        PeeweeException: If there is an error adding the version to the database

    Note:
        Call before any other database operation.
    """
    pp.debug(f"Instantiating database. {db_path}")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if not os.access(path=db_path.parent, mode=os.W_OK):
        msg = f"Write permission is not available on {db_path.parent}"
        raise AppDirectoryError(msg)

    database_proxy.initialize(SqliteDatabase(database=str(db_path), regexp_function=True))
    database_proxy.create_tables([Category, Command, CommandCategory, File, HalpInfo])

    try:
        halp_info, created = HalpInfo.get_or_create(id=1, defaults={"version": current_version})
        if not created:
            halp_info.version = current_version
            halp_info.save()
    except PeeweeException as e:
        pp.error(f"Failed to add current version to the database: {e}")
        raise


def db_tables_have_data(tables: list[type[Model]]) -> bool:
    """Check if any database tables contain records.

    Use to find out whether the database needs an index before a command reads it.

    Args:
        tables (list[type[Model]]): List of Peewee Model classes representing database tables to check

    Returns:
        bool: True if any table contains at least one record, False if all tables are empty

    Raises:
        PeeweeException: If there is an error accessing the database tables
    """
    try:
        return any(table.select().exists() for table in tables)
    except PeeweeException as e:
        pp.error(f"Failed to check data: {e}")
        raise


def db_clear_table_data(tables: list[type[Model]]) -> None:
    """Delete all records from specified database tables to reset their state.

    Use before the index is rebuilt. Keep the tables themselves.

    Args:
        tables (list[type[Model]]): List of Peewee Model classes representing database tables to clear.
            Each Model class should correspond to a table in the database.

    Raises:
        PeeweeException: If deletion fails due to database errors like lock conflicts, permission issues, or connectivity problems.
    """
    try:
        for table in tables:
            delete_count = table.delete().execute()
            pp.trace(f"Cleared {delete_count} records from {table.__name__}.")
    except PeeweeException as e:
        pp.error(f"Failed to clear data from {table.__name__}: {e}")
        raise
