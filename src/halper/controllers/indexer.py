"""Command to (re)create the index of commands."""

import glob
import re
from dataclasses import asdict
from pathlib import Path

import cappa
from nclutils import pp
from rich.progress import track

from halper.config import Config
from halper.models import (
    CategorizedCommand,
    Category,
    Command,
    CommandCategory,
    File,
    IndexResult,
)
from halper.utils import db_clear_table_data, db_tables_have_data, errors

from .command_settings import restore_command_settings, save_command_settings
from .parser import Parser

NO_FILES_FOUND_MESSAGE = "No files found matching the globs in your configuration."


class Indexer:
    """Create or rebuild the index of commands from the files that the configuration selects.

    Rebuild from scratch when the database has no commands, as on the first run.

    Args:
        config (Config): The settings that select and categorize the commands.
        rebuild (bool, optional): Specify whether to rebuild the index from scratch. Defaults to False.
    """

    def __init__(self, *, config: Config, rebuild: bool = False) -> None:
        self.config = config
        self.result = IndexResult()

        self.rebuild: bool = rebuild
        if not self.rebuild:
            self.rebuild = not db_tables_have_data([Command])

    def _add_files(self) -> None:
        """Search for and add files to the database based on user-defined glob patterns.

        Raises:
            errors.NoFilesFoundError: If no files are found matching the globs.
        """
        files = []

        for user_glob in self.config.file_globs:
            glob_path = re.sub(pattern=r"^~", repl=str(Path.home()), string=user_glob)

            pp.trace(f"Searching for files matching: {glob_path}")

            # The sh package replaces glob.glob with a version that has other parameter names
            found_files = glob.glob(glob_path, recursive=True)  # noqa: PTH207

            files.extend([Path(x) for x in found_files])
            self.result.glob_paths[user_glob] = len(found_files)
        files = [
            file
            for file in files
            if file.is_file()
            and (
                not self.config.file_exclude_regex
                or not re.search(
                    pattern=self.config.file_exclude_regex, string=str(file), flags=re.IGNORECASE
                )
            )
        ]

        if not files:
            raise errors.NoFilesFoundError

        # A symlink and its target are one file, and so are two globs that match the same path
        for file in dict.fromkeys(file.resolve() for file in files):
            File.get_or_create(name=file.name, path=file)

    def _add_categories(self) -> None:
        """Add categories from the configuration file to the database.

        Record their names in the result.
        """
        if not self.config.categories:
            return

        category_names = [category.name for category in self.config.categories]
        pp.trace(f"Indexing categories: {category_names}")

        Category.insert_many([asdict(category) for category in self.config.categories]).execute()
        self.result.categories.extend(category_names)

    @staticmethod
    def _add_commands(commands: list[CategorizedCommand]) -> None:
        """Insert a list of command details into the database.

        Args:
            commands (list[CategorizedCommand]): The commands to add.
        """
        for command in commands:
            row = Command.insert(
                name=command.name,
                code=command.code,
                file=command.file,
                command_type=command.command_type.name,
                description=command.description,
            ).execute()

            CommandCategory.insert_many(
                [{"command": row, "category": category} for category in command.categories]
            ).execute()

    def do_index(self) -> None:
        """Index commands from configured files into the database.

        Apply every change in one transaction, so a run that fails keeps the previous index and the user's settings.

        Execute a full indexing workflow to discover and store commands from source files. The workflow:
        1. Copies the user's command settings, unless rebuilding
        2. Clears existing database entries
        3. Loads configured categories
        4. Scans and indexes files matching configured globs
        5. Parses each file to extract commands
        6. Restores the user's command settings, unless rebuilding

        Run after command files or the configuration change.

        Raises:
            cappa.Exit: If no files are found matching the configured globs.
        """
        with Command._meta.database.atomic():  # noqa: SLF001
            saved_settings = None if self.rebuild else save_command_settings()

            db_clear_table_data([File, Category, Command, CommandCategory])

            self._add_categories()
            categories = list(Category.select())

            try:
                self._add_files()
            except errors.NoFilesFoundError as e:
                pp.error(NO_FILES_FOUND_MESSAGE)
                raise cappa.Exit(code=1) from e

            for file in track(
                sequence=File.select(), description="Processing files...", transient=True
            ):
                p = Parser(path=file.path, config=self.config, categories=categories)

                found_commands = p.parse()
                self.result.files[Path(file.path)] = len(found_commands)
                if not found_commands:
                    continue
                self._add_commands(found_commands)
                pp.trace(f"Add {len(found_commands)} commands from '{file.path}'")

            if saved_settings:
                restore_command_settings(saved_settings)

            self.result.total_commands = Command.select().count()
