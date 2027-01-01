"""Helpers for CLI subcommands."""

from typing import TypeAlias

import cappa
from nclutils import pp
from peewee import DoesNotExist

from halper import constants
from halper.config import Config, ConfigError, load_config
from halper.constants import VERSION
from halper.halp import (
    ConfigCommand,
    Halp,
    HideCommand,
    IndexCommand,
    ListCommand,
    SearchCommand,
    UnhideCommand,
)
from halper.models import Command
from halper.utils import db_tables_have_data, init_database

NO_CONFIG_FILE_MESSAGE = "No configuration file found, create one with halp config"
NO_INDEXED_COMMANDS_MESSAGE = "No indexed commands found in database."

Subcommand: TypeAlias = (
    IndexCommand | SearchCommand | ListCommand | ConfigCommand | UnhideCommand | HideCommand
)


def prepare_subcommand(*, halp: Halp, subcommand: Subcommand) -> None:
    """Configure output for a subcommand that needs no settings.

    Args:
        halp: The command line arguments that apply to every subcommand.
        subcommand: The subcommand to run.
    """
    pp.configure(verbosity=halp.verbosity.value)

    pp.trace(f"Halper v{VERSION} Trace")
    pp.trace(f"Propagated Args: {halp.__dict__}")
    pp.trace(f"Subcommand Args: {subcommand.__dict__}")


def _load_user_config() -> Config:
    """Load the settings, and print every problem found in them.

    Returns:
        Config: The settings for this run.

    Raises:
        cappa.Exit: Exit with code 1 if there is no user config file or a setting is invalid.
    """
    if not constants.USER_CONFIG_PATH.exists():
        pp.error(NO_CONFIG_FILE_MESSAGE)
        raise cappa.Exit(code=1)

    try:
        loaded = load_config()
    except ConfigError as e:
        for error in e.errors:
            pp.error(error)
        raise cappa.Exit(code=1) from e

    for warning in loaded.warnings:
        pp.warning(warning)
    pp.trace(f"Settings: {loaded.config}")
    return loaded.config


def initialize_subcommand(
    *, halp: Halp, subcommand: Subcommand, require_db_content: bool = False
) -> Config:
    """Load the settings and connect the database before a subcommand runs.

    Args:
        halp: The command line arguments that apply to every subcommand.
        subcommand: The subcommand to run.
        require_db_content: Stop if the database has no indexed commands. Defaults to False.

    Returns:
        Config: The settings for this run.

    Raises:
        cappa.Exit: Exit with code 1 if the settings cannot load, or if database content is
            required but missing.
    """
    prepare_subcommand(halp=halp, subcommand=subcommand)
    config = _load_user_config()
    init_database(current_version=VERSION, db_path=config.db_path)

    if require_db_content and not db_tables_have_data([Command]):
        pp.warning(NO_INDEXED_COMMANDS_MESSAGE)
        pp.info(
            "Make sure your configuration file is up to date and run `halp index` to index your commands."
        )
        raise cappa.Exit(code=1)

    return config


def set_commands_hidden(*, command_ids: list[str], hidden: bool) -> None:
    """Hide or unhide commands, and print each one that changes.

    Check that every ID is a number before the first change. An ID that is not in the database
    stops the run, but the commands before it stay changed.

    Args:
        command_ids: The IDs that the user gave. Each item can hold several, separated by commas.
        hidden: True to hide the commands, False to show them again.

    Raises:
        cappa.Exit: Exit with code 1 if there is no ID, an ID is not an integer, or no
            command has it.
    """
    separate_ids = [
        command_id for item in command_ids for command_id in item.split(",") if command_id.strip()
    ]
    try:
        database_ids = [int(command_id) for command_id in separate_ids]
    except ValueError as e:
        pp.error(f"All commands must be integers: {', '.join(separate_ids)}")
        raise cappa.Exit(code=1) from e

    if not database_ids:
        pp.error(f"No command IDs found in: {' '.join(command_ids)}")
        raise cappa.Exit(code=1)

    for database_id in database_ids:
        try:
            command = Command.get(database_id)
        except DoesNotExist as e:
            pp.error(f"Command not found: {database_id}")
            raise cappa.Exit(code=1) from e

        command.hidden = hidden
        command.save()

        pp.success(f"{'Hide' if hidden else 'Unhide'} {command.name} (#{command.id})")
