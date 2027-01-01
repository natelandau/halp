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
class CategorizedCommand(ParsedCommand):
    """Add the database records that a parsed command links to."""

    categories: list[Category]
    file: File
