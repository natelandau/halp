"""Copies of the settings that users give to commands, to restore after the index is rebuilt."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SavedCommand:
    """Hold a command's settings, with the values that identify it in the next index."""

    name: str
    code: str
    file_path: str | None
    description: str | None
    hidden: bool
    has_custom_description: bool


@dataclass(frozen=True)
class SavedCategoryLink:
    """Hold a category that the user chose for a command."""

    command: SavedCommand
    category_name: str


@dataclass(frozen=True)
class SavedSettings:
    """Hold every setting to restore after the index is cleared."""

    commands: tuple[SavedCommand, ...]
    category_links: tuple[SavedCategoryLink, ...]
