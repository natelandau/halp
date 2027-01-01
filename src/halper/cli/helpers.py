"""Helpers for CLI subcommands."""

from typing import TypeAlias

import cappa
from nclutils import pp
from nclutils.utils import check_python_version

from halper import constants
from halper.config import Config, ConfigError, load_config
from halper.constants import VERSION, PrintLevel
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

Subcommand: TypeAlias = (
    IndexCommand | SearchCommand | ListCommand | ConfigCommand | UnhideCommand | HideCommand
)


def prepare_subcommand(*, halp: Halp, subcommand: Subcommand) -> None:
    """Configure output and check the Python version, for a subcommand that needs no settings.

    Args:
        halp: The command line arguments that apply to every subcommand.
        subcommand: The subcommand to run.

    Raises:
        cappa.Exit: Exit with code 1 if the Python version is less than 3.11.
    """
    pp.configure(
        verbosity=1
        if halp.verbosity == PrintLevel.DEBUG
        else 2
        if halp.verbosity == PrintLevel.TRACE
        else 0
    )

    if not check_python_version(3, 11):
        pp.error("Python version must be >= 3.11")
        raise cappa.Exit(code=1)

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
        pp.error("No configuration file found, create one with halp config")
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
        pp.warning("No indexed commands found in database.")
        pp.info(
            "Make sure your configuration file is up to date and run `halp index` to index your commands."
        )
        raise cappa.Exit(code=1)

    return config
