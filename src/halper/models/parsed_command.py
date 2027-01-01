"""Representations of a command that a file defines, before it is in the database."""

from dataclasses import dataclass

from halper.constants import CommandType

from .category import Category
from .file import File


@dataclass(frozen=True)
class ParsedCommand:
    """Hold what the text of a file says about one command."""

    name: str
    code: str
    description: str | None
    command_type: CommandType


@dataclass(frozen=True)
class ParsedFile:
    """Hold the commands in one file, and the lines that look like a command but are not readable."""

    commands: tuple[ParsedCommand, ...]
    unreadable_lines: tuple[str, ...]


@dataclass(frozen=True)
class CategorizedCommand(ParsedCommand):
    """Add the database records that a parsed command links to."""

    categories: list[Category]
    file: File
