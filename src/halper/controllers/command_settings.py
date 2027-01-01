"""Keep the settings that users give to commands when the index is rebuilt."""

from nclutils import pp
from peewee import Expression

from halper.models import (
    Category,
    Command,
    CommandCategory,
    File,
    SavedCategoryLink,
    SavedCommand,
    SavedSettings,
)


def _is_same_command(*, name: str, code: str, file_path: str | None) -> Expression:
    """Build a query condition that selects the commands with a name and code in one file.

    Compare paths, because a file can get a different ID each time the index is built.
    """
    is_from_file = (
        Command.file.is_null()
        if file_path is None
        else Command.file << File.select().where(File.path == file_path)
    )
    return (Command.name == name) & (Command.code == code) & is_from_file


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


def _first_duplicate(command: Command) -> Command:
    """Find the first command in a file with the same name and code.

    A custom category on any of the duplicates goes to the first one.
    """
    return (
        Command.select()
        .where(
            _is_same_command(
                name=command.name,
                code=command.code,
                file_path=command.file.path if command.file else None,
            )
        )
        .order_by(Command.id)
        .get()
    )


def save_command_settings() -> SavedSettings:
    """Copy the user's settings out of the database, before the index is cleared.

    Returns:
        SavedSettings: The hidden commands, custom descriptions, and custom category links.
    """
    commands = Command.select().where(Command.hidden | Command.has_custom_description)
    custom_links = CommandCategory.select().where(CommandCategory.is_custom)

    settings = SavedSettings(
        commands=tuple(_copy_command(command) for command in commands),
        category_links=tuple(
            SavedCategoryLink(
                command=_copy_command(_first_duplicate(link.command)),
                category_name=link.category.name,
            )
            for link in custom_links
        ),
    )
    pp.debug("Transferred data to temporary tables")
    return settings


def _restore_command(saved: SavedCommand) -> None:
    """Apply a hidden status and a custom description to the matching commands."""
    is_match = _is_same_command(name=saved.name, code=saved.code, file_path=saved.file_path)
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
        is_match &= Command.description == saved.description

    num_rows = Command.update(**new_values).where(is_match).execute()

    message = f"Persist {' and '.join(restored)} for: {saved.name}"
    if num_rows > 1:
        message += f". {num_rows} commands matched."
    pp.trace(message)


def _restore_category_link(link: SavedCategoryLink) -> None:
    """Replace a command's automatic categories with the one that the user chose."""
    saved = link.command
    command = Command.get_or_none(
        _is_same_command(name=saved.name, code=saved.code, file_path=saved.file_path)
        & (Command.description == saved.description)
        & (Command.hidden == saved.hidden)
        & (Command.has_custom_description == saved.has_custom_description)
    )
    category = Category.get_or_none(name=link.category_name)

    if not command or not category:
        return

    CommandCategory.delete().where(
        (CommandCategory.command == command) & (CommandCategory.category != category)
    ).execute()

    CommandCategory.create(command=command, category=category, is_custom=True)

    pp.trace(f"Persist custom category for: {saved.name}")


def restore_command_settings(settings: SavedSettings) -> None:
    """Apply the user's saved settings to the new index.

    Args:
        settings (SavedSettings): The settings copied before the index was cleared.
    """
    for saved in settings.commands:
        _restore_command(saved)

    # A link matches on the settings that the commands have after the first loop
    for link in settings.category_links:
        _restore_category_link(link)

    pp.debug("Merged old and new data")
