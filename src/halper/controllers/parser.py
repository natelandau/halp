"""Parse files for commands and find the categories that each command belongs to."""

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
    """Extract the commands in one file, and find the categories that each one belongs to.

    Add a `File` row for the file, and the `uncategorized` category when a command needs it. Leave the commands themselves to the caller to store.
    """

    def __init__(
        self, *, path: Path | str, config: Config, categories: Sequence[Category] | None = None
    ) -> None:
        """Initialize the parser with a file path.

        Resolve the path, and add a `File` row for it if the database has none. Regexes match in
        any letter case.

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

        Put a command that matches no category in `uncategorized`, and create that category if the database does not have it.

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
        """Extract and categorize the commands in the file, without storing them.

        Leave out commands that match the ignore regex from the configuration. Give no commands for a file that cannot be parsed.

        Returns:
            list[CategorizedCommand]: The commands to store, with their categories and file.
        """
        command_name_ignore_regex = self.config.command_name_ignore_regex

        categorized_commands: list[CategorizedCommand] = []

        try:
            commands = file_parser(self.config.comment_placement).many().parse(self._read_text())
        except ParseError as e:
            pp.trace(f"No commands found in file {self.path}: {e}")
            return categorized_commands

        for command in commands:
            if command_name_ignore_regex and re.search(
                pattern=command_name_ignore_regex, string=command.name, flags=self.regex_flags
            ):
                pp.trace(f"Ignored command '{command.name}' in {self.path}")
                continue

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
