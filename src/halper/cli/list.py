"""List subcommand."""

import cappa
from nclutils import pp

from halper.controllers import fetch_categories, fetch_commands_from_category
from halper.halp import Halp, ListCommand
from halper.models import Command
from halper.views import category_count_view, column_view, command_table_view

from .helpers import initialize_subcommand

NO_CATEGORY_FOUND_MESSAGE = "No category found matching: '{category}'"


def list_command(halp: Halp, cmd: ListCommand) -> None:
    """Display filtered command information in a formatted table view.

    List and display commands from the database in a tabular format, with options to filter by category and control the output format. This function serves as the main handler for the 'list' subcommand, allowing users to browse available commands and categories in an organized way.

    Args:
        halp (Halp): Application configuration and settings object.
        cmd (ListCommand): Command line arguments and flags for the list subcommand.

    Raises:
        cappa.Exit: Exit with code 1 if there's a database error, or code 0 for normal completion
            after displaying categories.

    The function supports two main modes:
        1. Category-based listing: Filter and display commands by category, or show category statistics
        2. Full listing: Display all commands in a single table with configurable detail levels
    """
    initialize_subcommand(halp=halp, subcommand=cmd, require_db_content=True)
    if cmd.category or cmd.list_categories:
        categories = fetch_categories(cmd.category)

        if not categories:
            pp.error(NO_CATEGORY_FOUND_MESSAGE.format(category=cmd.category))
            raise cappa.Exit(code=1)

        if cmd.list_categories:
            pp.console().print("")
            command_counts = {
                category.name: len(
                    fetch_commands_from_category(category=category, show_hidden=cmd.show_hidden)
                )
                for category in categories
            }
            pp.console().print(category_count_view(command_counts))
            raise cappa.Exit(code=0)

        for category in categories:
            cat_commands = fetch_commands_from_category(
                category=category, show_hidden=cmd.show_hidden
            )
            if cmd.short:
                columns = column_view(
                    strings=[x.name for x in cat_commands], name=f"{category.name} command"
                )
                pp.console().print(columns)
                pp.console().print("")
                continue

            table = command_table_view(
                commands=cat_commands,
                full_output=cmd.full,
                show_categories=False,
                show_hidden=cmd.show_hidden,
                title=f"[bold underline]{category.name}[/bold underline]\n{category.description}"
                if category.description
                else category.name,
            )
            if table:
                pp.console().print(table)

        raise cappa.Exit(code=0)

    results = Command.select().where(Command.hidden == cmd.show_hidden).order_by(Command.name)

    if not results:
        pp.info("No commands found")
        raise cappa.Exit(code=1)

    if cmd.short:
        columns = column_view(strings=[x.name for x in results], name="command")
        pp.console().print(columns)
        raise cappa.Exit(code=0)

    table = command_table_view(
        commands=list(results),
        full_output=cmd.full,
        show_categories=True,
        show_hidden=cmd.show_hidden,
    )
    pp.console().print(table)
    raise cappa.Exit(code=0)
