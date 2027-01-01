"""Views for list subcommand."""

from typing import TYPE_CHECKING

from rich import box
from rich.columns import Columns
from rich.markup import escape
from rich.syntax import Syntax
from rich.table import Table

from halper.constants import CommandType
from halper.models import Category, Command
from halper.utils import pluralize

from .commands import code_syntax

if TYPE_CHECKING:
    from collections.abc import Callable

CATEGORY_HEADER = "Category"
COMMAND_COUNT_HEADER = "# Commands"


def column_view(strings: list[str], name: str) -> Columns:
    """Create a formatted column view for displaying strings in a terminal.

    Create a Rich Columns object that displays a list of strings in a formatted column layout with an auto-generated title showing the count.

    Args:
        strings (list[str]): List of strings to display in columns
        name (str): Singular form of the item name, used to generate plural title

    Returns:
        Columns: Rich Columns object configured with the provided strings and formatting
    """
    return Columns(
        renderables=[escape(string) for string in strings],
        equal=True,
        expand=True,
        title=f"[bold underline]{len(strings)} {escape(pluralize(noun=name, count=len(strings)))}[/bold underline]",
    )


def _describe_command(command: Command) -> str | Syntax:
    """Return the description, or the code of an alias or export that has none."""
    if command.description:
        return escape(command.description)
    if command.command_type in {CommandType.ALIAS.name, CommandType.EXPORT.name}:
        return code_syntax(command)
    return ""


def category_title(category: Category) -> str:
    """Return the title for a category's table, with its description if it has one.

    Args:
        category (Category): The category that the table lists.

    Returns:
        str: The title, as rich markup.
    """
    if category.description:
        return f"[bold underline]{escape(category.name)}[/bold underline]\n{escape(category.description)}"
    return escape(category.name)


def command_table_view(
    commands: list[Command],
    title: str = "",
    *,
    show_categories: bool = False,
    show_hidden: bool = False,
    full_output: bool = False,
) -> Table | None:
    """Create a rich table displaying command information.

    Create a formatted table showing command details like name, categories, type and description.

    Args:
        commands (list[Command]): List of Command objects to display
        title (str, optional): Title for the table, as rich markup. Defaults to "".
        show_categories (bool, optional): Show category column. Defaults to False.
        show_hidden (bool, optional): Show the ID column, which unhiding a command needs. Defaults to False.
        full_output (bool, optional): Show the type, ID, and file columns. Defaults to False.

    Returns:
        Table | None: Rich Table object containing formatted command data, or None if no commands to display

    Always show the command name and description. `full_output` adds the type, ID, and file name, but not the categories.
    """
    if not commands:
        return None

    table = Table(
        box=box.HORIZONTALS,
        expand=False,
        show_header=True,
        title=title or None,
        caption=f"{len(commands)} {pluralize(noun='command', count=len(commands))}",
        caption_justify="right",
    )
    columns: list[tuple[str, str, bool, Callable[[Command], str | Syntax]]] = [
        ("Command", "bold", True, lambda command: escape(command.name)),
        (
            CATEGORY_HEADER,
            "dim",
            show_categories,
            lambda command: escape(", ".join(command.category_names)),
        ),
        ("Description", "", True, _describe_command),
        ("Type", "dim", full_output, lambda command: command.command_type.title()),
        ("ID", "dim cyan", full_output or show_hidden, lambda command: str(command.id)),
        (
            "File",
            "dim",
            full_output,
            lambda command: escape(command.file.name) if command.file else "",
        ),
    ]
    # Skip hidden columns before rendering, because some cells need a database query
    visible_columns = [
        (header, style, render) for header, style, is_visible, render in columns if is_visible
    ]

    for header, style, _ in visible_columns:
        table.add_column(header=header, style=style)

    for command in commands:
        table.add_row(*[render(command) for _, _, render in visible_columns])

    return table


def category_count_view(command_counts: dict[str, int]) -> Table:
    """Create a grid that shows how many commands each category has.

    Args:
        command_counts (dict[str, int]): The number of commands for each category name.

    Returns:
        Table: A rich Table object.
    """
    table = Table.grid(expand=False, padding=(0, 5))
    table.add_column()
    table.add_column()
    table.add_row(CATEGORY_HEADER, COMMAND_COUNT_HEADER, style="bold underline")
    for category_name, count in command_counts.items():
        table.add_row(escape(category_name), f"{count}")
    return table
