"""Views for commands."""

from nclutils import pp
from rich.syntax import Syntax
from rich.table import Table

from halper.constants import CommandType
from halper.models import Command


def escape_description(command: Command) -> str:
    """Return a command's description, with brackets that rich does not read as markup."""
    return command.description.replace("[", "\\[") if command.description else ""


def code_syntax(command: Command, *, padding: bool = False) -> Syntax:
    """Highlight a command's code as shell script.

    Args:
        command (Command): The command that has the code.
        padding (bool, optional): Add space around the code. Defaults to False.

    Returns:
        Syntax: The code. An export also shows its name.
    """
    pad = (1, 2) if padding else (0, 0)

    match command.command_type:
        case CommandType.ALIAS.name:
            return Syntax(code=command.code, lexer="shell", dedent=True, padding=pad)
        case CommandType.EXPORT.name:
            return Syntax(
                code=f"{command.name}={command.code}", lexer="shell", dedent=True, padding=pad
            )
        case CommandType.FUNCTION.name:
            code = command.code.splitlines()
            if code and not code[0] and len(code) > 1:
                code = code[1:]
            return Syntax(code="\n".join(code), lexer="shell", dedent=True, padding=pad)
        case _:
            return Syntax(code=command.code, lexer="shell")


def _command_detail_table(command: Command, *, found_in_tldr: bool = False) -> Table:
    """Create a rich table displaying command details in a formatted layout.

    Generate a table containing comprehensive information about a command, including its name,
    ID, description, categories, type, file location, and code. The table is formatted using
    rich styling for enhanced readability in the terminal.

    Args:
        command (Command): The command to describe.
        found_in_tldr (bool): Whether the command has an entry in the tldr documentation.
            If True, adds a row indicating how to view the tldr entry. Defaults to False.

    Returns:
        rich.table.Table: A formatted grid table containing command details with styled text
            and syntax highlighting for code sections.
    """
    grid = Table.grid(expand=False, padding=(0, 1))
    grid.add_column(style="bold")
    grid.add_column()
    grid.add_row("Command:", f"[bold]{command.name}[/bold]")
    grid.add_row("Halp ID #:", f"[cyan]{command.id!s}[/cyan]", style="dim")
    grid.add_row("Description:", escape_description(command))
    grid.add_row("Categories:", ", ".join(command.category_names))
    grid.add_row("Type:", command.command_type.title())
    grid.add_row("File:", f"[dim]{command.file.path if command.file else ''}[/dim]")
    if command.hidden:
        grid.add_row("Marked as hidden:", "Yes")
    if found_in_tldr:
        grid.add_row("TLDR:", f"View TLDR entry with [code]tldr {command.name}[/code]")
    grid.add_row("Code:", code_syntax(command=command, padding=True))
    return grid


def command_detail_view(commands: list[Command], input_string: str, *, found_in_tldr: bool) -> None:
    """Display detailed command information in a formatted table view.

    When multiple commands match, display a header showing the match count and separate each command with a horizontal rule.

    Args:
        commands (list[Command]): List of Command objects containing details to display
        input_string (str): Original search string used to find these commands, shown in header
        found_in_tldr (bool): Indicate if command documentation exists in tldr pages
    """
    print_separator = len(commands) > 1

    if print_separator:
        pp.info(f"Found {len(commands)} commands matching: {input_string}")

    for command in commands:
        if print_separator:
            pp.console().rule()

        pp.console().print(_command_detail_table(command=command, found_in_tldr=found_in_tldr))

    if print_separator:
        pp.console().rule()
