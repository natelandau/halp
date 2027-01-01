"""Command to (re)create the index of commands."""

import glob
import re
from dataclasses import asdict
from pathlib import Path

import cappa
from nclutils import pp
from peewee import Expression
from rich.progress import track

from halper.config import Config
from halper.models import (
    CategorizedCommand,
    Category,
    Command,
    CommandCategory,
    File,
    IndexResult,
    SavedCategoryLink,
    SavedCommand,
    SavedSettings,
)
from halper.utils import db_clear_table_data, db_tables_have_data, errors

from .parser import Parser

NO_FILES_FOUND_MESSAGE = "No files found matching the globs in your configuration."


class Indexer:
    """Indexer class for creating and rebuilding the index of commands from configuration and file data.

    Initialize the indexer to create or rebuild the index of commands. The indexer scans for command files based on the configuration settings and updates the database accordingly.

    Args:
        config (Config): The settings that select and categorize the commands.
        rebuild (bool, optional): Specify whether to rebuild the index from scratch. Defaults to False.
    """

    def __init__(self, *, config: Config, rebuild: bool = False) -> None:
        self.config = config
        self.result = IndexResult()

        # Set rebuild flag
        self.rebuild: bool = rebuild

        # If no data in the database, set rebuild flag to True. Useful for first run.
        if not self.rebuild:
            self.rebuild = not db_tables_have_data([Command])

    def _add_files(self) -> None:
        """Search for and add files to the database based on user-defined glob patterns.

        Raises:
            errors.NoFilesFoundError: If no files are found matching the globs.
        """
        files = []

        for user_glob in self.config.file_globs:
            # Expand '~' to home directory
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

        for file in files:
            File.get_or_create(name=file.name, path=file)

    @staticmethod
    def _is_from_file(file_path: str | None) -> Expression:
        """Build a query condition that selects the commands indexed from the same file.

        Compare paths, because a file can get a different ID each time the index is built.
        """
        if file_path is None:
            return Command.file.is_null()
        return Command.file << File.select().where(File.path == file_path)

    @staticmethod
    def _copy_command(command: Command) -> SavedCommand:
        """Copy a command's settings out of the database."""
        return SavedCommand(
            name=command.name,
            code=command.code,
            file_path=command.file.path if command.file else None,
            description=command.description,
            hidden=command.hidden,
            has_custom_description=command.has_custom_description,
        )

    def _save_settings(self) -> SavedSettings:
        """Copy the user's settings out of the database, before the index is cleared.

        Returns:
            SavedSettings: The hidden commands, custom descriptions, and custom category links.
        """
        commands = Command.select().where(Command.hidden | Command.has_custom_description)
        custom_links = CommandCategory.select().where(CommandCategory.is_custom)

        settings = SavedSettings(
            commands=tuple(self._copy_command(command) for command in commands),
            category_links=tuple(
                SavedCategoryLink(
                    command=self._copy_command(self._first_duplicate(link.command)),
                    category_name=link.category.name,
                )
                for link in custom_links
            ),
        )
        pp.debug("Transferred data to temporary tables")
        return settings

    @staticmethod
    def _first_duplicate(command: Command) -> Command:
        """Find the first command in a file with the same name and code.

        A custom category on any of the duplicates goes to the first one.
        """
        return (
            Command.select()
            .where(
                (Command.name == command.name)
                & (Command.code == command.code)
                & (Command.file == command.file)
            )
            .order_by(Command.id)
            .get()
        )

    def _restore_settings(self, settings: SavedSettings) -> None:
        """Apply the user's saved settings to the new index.

        Args:
            settings (SavedSettings): The settings copied before the index was cleared.
        """
        for saved in settings.commands:
            is_same_command = (
                (Command.name == saved.name)
                & (Command.code == saved.code)
                & self._is_from_file(saved.file_path)
            )
            new_values: dict[str, str | bool | None] = {}
            restored: list[str] = []

            if saved.hidden:
                new_values["hidden"] = True
                restored.append("hidden status")
            if saved.has_custom_description:
                new_values["description"] = saved.description
                new_values["has_custom_description"] = True
                restored.append("custom description")
            else:
                # A custom description is not in the file, so only an original one can match
                is_same_command &= Command.description == saved.description

            num_rows = Command.update(**new_values).where(is_same_command).execute()

            message = f"Persist {' and '.join(restored)} for: {saved.name}"
            if num_rows > 1:
                message += f". {num_rows} commands matched."
            pp.trace(message)

        for link in settings.category_links:
            command = Command.get_or_none(
                (Command.name == link.command.name)
                & (Command.code == link.command.code)
                & self._is_from_file(link.command.file_path)
                & (Command.description == link.command.description)
                & (Command.hidden == link.command.hidden)
                & (Command.has_custom_description == link.command.has_custom_description)
            )
            category = Category.get_or_none(name=link.category_name)

            if not command or not category:
                continue

            # Delete auto-assigned categories
            CommandCategory.delete().where(
                (CommandCategory.command == command) & (CommandCategory.category != category)
            ).execute()

            CommandCategory.create(command=command, category=category, is_custom=True)

            pp.trace(f"Persist custom category for: {link.command.name}")

        pp.debug("Merged old and new data")

    def _add_categories(self) -> None:
        """Add categories from the configuration file to the database.

        Processes and inserts categories defined in the configuration into the database.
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

        This function enables maintaining an up-to-date searchable index of commands as source files change. Run this after modifying command files or changing the configuration.

        Raises:
            cappa.Exit: If no files are found matching the configured globs.
        """
        with Command._meta.database.atomic():  # noqa: SLF001
            saved_settings = None if self.rebuild else self._save_settings()

            # Clear production database entries
            db_clear_table_data([File, Category, Command, CommandCategory])

            # Add categories to the database
            self._add_categories()
            categories = list(Category.select())

            # Add files to the database
            try:
                self._add_files()
            except errors.NoFilesFoundError as e:
                pp.error(NO_FILES_FOUND_MESSAGE)
                raise cappa.Exit(code=1) from e

            # Add commands to the database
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
                self._restore_settings(saved_settings)

            # Build details on command updates
            self.result.total_commands = Command.select().count()

            if saved_settings:
                pp.debug("Dropped temporary tables")
