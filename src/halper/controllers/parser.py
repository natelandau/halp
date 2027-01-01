"""Parses files for commands and adds them to the database."""

import re
from collections.abc import Sequence
from pathlib import Path

from nclutils import pp
from parsy import ParseError

from halper.config import Config
from halper.constants import UNCATEGORIZED_NAME
from halper.models import CategorizedCommand, Category, File, ParsedCommand
from halper.utils.text_parsers import file_parser


class Parser:
    """Extract shell script components from files and categorize them for database storage.

    This class handles parsing of command files, extracting relevant details like command names, code, and descriptions. It then categorizes these commands based on predefined patterns in the configuration before updating the database with this information.
    """

    def __init__(
        self, *, path: Path | str, config: Config, categories: Sequence[Category] | None = None
    ) -> None:
        """Initialize the parser with a file path.

        Resolve the provided file path and set up the parser to process the file. Regexes
        match in any letter case.

        Args:
            path (Path | str): The path of the file to parse.
            config (Config): The settings that select the commands to keep.
            categories (Sequence[Category] | None): The categories to match commands against. Pass
                them when parsing many files, to read them from the database once. Defaults to
                every category in the database.
        """
        if isinstance(path, str):
            path = Path(path)

        self.path = path.expanduser().resolve()
        self.config = config
        self.categories = list(Category.select()) if categories is None else categories
        self.regex_flags = re.IGNORECASE
        self.file = self._fetch_file_record()

    def _fetch_file_record(self) -> File:
        """Retrieve or create a file record in the database for the current file.

        Check the database for an existing record of the file. If not found, create a new record.

        Returns:
            File: The database record corresponding to the current file.
        """
        file, created = File.get_or_create(
            name=self.path.name,
            path=str(self.path),
            defaults={},
        )

        if created:
            pp.debug(f"Added file '{file.name}' to database")
        else:
            pp.trace(f"File '{file.name}' already exists in database")

        return file

    def _read_text(self) -> str:
        """Read the file, and keep its commands even when some bytes are not valid UTF-8.

        Returns:
            str: The file's text, with a replacement character for each invalid byte sequence.
        """
        try:
            return self.path.read_text(encoding="utf-8")
        except UnicodeDecodeError as e:
            pp.warning(f"{self.path} is not valid UTF-8; replaced the invalid characters ({e})")
            return self.path.read_text(encoding="utf-8", errors="replace")

    def _categorize_command(self, command: ParsedCommand) -> list[Category]:
        """Categorize a command based on regex patterns defined in categories.

        Use the provided command details to match against category regex patterns. If a command matches a category pattern, categorize the command accordingly.

        Args:
            command (ParsedCommand): The parsed command details.

        Returns:
            list[Category]: A list of categories that the command belongs to.
        """
        matched_categories = [
            category
            for category in self.categories
            if any(
                pattern and text and re.search(pattern=pattern, string=text, flags=self.regex_flags)
                for pattern, text in (
                    (category.code_regex, command.code),
                    (category.comment_regex, command.description),
                    (category.command_name_regex, command.name),
                    (category.path_regex, str(self.path)),
                )
            )
        ]
        if matched_categories:
            return matched_categories

        default_cat, _ = Category.get_or_create(
            name=UNCATEGORIZED_NAME, defaults={"description": "Uncategorized commands"}
        )
        return [default_cat]

    def parse(self) -> list[CategorizedCommand]:
        """Parse the file and update the database with extracted command details.

        Read the file, extract command details, categorize them, and compile a list of commands with their associated categories. Ignore commands based on the ignore regex from the configuration.

        Returns:
            list[CategorizedCommand]: The commands to store, with their categories and file.
        """
        # Ignore commands that match the ignore regex
        command_name_ignore_regex = self.config.command_name_ignore_regex

        categorized_commands: list[CategorizedCommand] = []

        # Parse the file
        try:
            commands = file_parser(self.config.comment_placement).many().parse(self._read_text())
        except ParseError as e:
            pp.trace(f"No commands found in file {self.path}: {e}")
            return categorized_commands

        for command in commands:
            # Pass over commands that match the ignore regex
            if command_name_ignore_regex and re.search(
                pattern=command_name_ignore_regex, string=command.name, flags=self.regex_flags
            ):
                pp.trace(f"Ignored command '{command.name}' in {self.path}")
                continue

            # Find categories for command
            categorized_commands.append(
                CategorizedCommand(
                    name=command.name,
                    code=command.code,
                    description=command.description,
                    command_type=command.command_type,
                    categories=self._categorize_command(command),
                    file=self.file,
                )
            )

        return categorized_commands
