"""Views for list subcommand."""

from rich import box
from rich.columns import Columns
from rich.table import Table

from halper.constants import CommandType
from halper.models import Command
from halper.utils import pluralize

from .commands import code_syntax

CATEGORY_HEADER = "Category"
COMMAND_COUNT_HEADER = "# Commands"


def column_view(strings: list[str], name: str) -> Columns:
    """Create a formatted column view for displaying strings in a terminal.

    Create a Rich Columns object that displays a list of strings in a formatted column layout with an auto-generated title showing the count. Useful for presenting lists of items in an organized, space-efficient way with consistent column widths.

    Args:
        strings (list[str]): List of strings to display in columns
        name (str): Singular form of the item name, used to generate plural title

    Returns:
        Columns: Rich Columns object configured with the provided strings and formatting
    """
    return Columns(
        renderables=strings,
        equal=True,
        expand=True,
        title=f"[bold underline]{len(strings)} {pluralize(noun=name, count=len(strings))}[/bold underline]",
    )


def command_table_view(
    commands: list[Command],
    title: str = "",
    *,
    show_categories: bool = False,
    show_hidden: bool = False,
    full_output: bool = False,
) -> Table | None:
    """Create a rich table displaying command information.

    Create a formatted table showing command details like name, categories, type and description. Useful for presenting command data in a clear, organized way with configurable display options.

    Args:
        commands (list[Command]): List of Command objects to display
        title (str, optional): Title text for the table. Defaults to "".
        show_categories (bool, optional): Show category column. Defaults to False.
        show_hidden (bool, optional): Show the ID column, which unhiding a command needs. Defaults to False.
        full_output (bool, optional): Show all available columns. Defaults to False.

    Returns:
        Table | None: Rich Table object containing formatted command data, or None if no commands to display

    The table adapts its columns based on the display options:
    - Basic view shows command name and description
    - Categories view adds category column
    - Full view shows all columns including type, ID and file path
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
    columns = [
        ("Command", "bold", True),
        (CATEGORY_HEADER, "dim", show_categories),
        ("Description", "", True),
        ("Type", "dim", full_output),
        ("ID", "dim cyan", full_output or show_hidden),
        ("File", "dim", full_output),
    ]

    for column in columns:
        name, style, display = column
        if display:
            table.add_column(header=name, style=style)

    for c in commands:
        description = (
            c.escaped_desc
            if c.description
            else code_syntax(c)
            if c.command_type in {CommandType.ALIAS.name, CommandType.EXPORT.name}
            else ""
        )
        row_values = [
            c.name,
            ", ".join(c.category_names) if show_categories else "",
            description,
            c.command_type.title() if full_output else "",
            str(c.id) if full_output or show_hidden else "",
            c.file.name if full_output and c.file else "",
        ]

        table.add_row(
            *[value for value, (_, _, display) in zip(row_values, columns, strict=False) if display]
        )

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
        table.add_row(category_name, f"{count}")
    return table
