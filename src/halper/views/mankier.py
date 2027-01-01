"""Views for command explanations from mankier.com."""

from rich.markdown import Markdown
from rich.markup import escape
from rich.table import Table


def mankier_table_view(command_text: str, *, description: str, explanation: str) -> Table:
    """Create a grid that explains a command, from the text that mankier.com returns.

    Args:
        command_text (str): The command that the user searched for, with its options.
        description (str): What the command does, as Markdown.
        explanation (str): What each option does.

    Returns:
        Table: A rich Table object.
    """
    grid = Table.grid(expand=False, padding=(0, 1))
    grid.add_column(style="bold")
    grid.add_column()

    grid.add_row("Command:", f"[bold]{escape(command_text)}[/bold]")
    grid.add_row("Description:", Markdown(description))
    grid.add_row("Explanation:", escape(explanation))

    return grid
