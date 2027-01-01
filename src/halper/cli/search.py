"""Search subcommand."""

import contextlib
import re
import sys

import cappa
import sh
from nclutils import pp
from peewee import PeeweeException

from halper.config import find_regex_error
from halper.halp import Halp, SearchCommand
from halper.models import Command
from halper.utils import (
    errors,
    get_mankier_description,
    get_mankier_explanation,
    get_tldr_command,
)
from halper.views import command_detail_view, mankier_table_view

from .helpers import initialize_subcommand

NO_COMMAND_FOUND_MESSAGE = "No command found matching: {search_string}"


def _find_commands(cmd: SearchCommand) -> list[Command]:
    """Find the indexed commands that match a search.

    Args:
        cmd (SearchCommand): The arguments of the search subcommand.

    Returns:
        list[Command]: The matching commands.

    Raises:
        cappa.Exit: Exit with code 1 if the pattern is not a valid regex or the database cannot be
            read.
    """
    is_pattern = cmd.regex or cmd.search_code
    if is_pattern and (error := find_regex_error(cmd.input_string)):
        pp.error(f"Invalid regex '{cmd.input_string}': {error}")
        raise cappa.Exit(code=1)

    query = Command.select().where(Command.hidden == cmd.show_hidden)
    if not is_pattern:
        query = query.where(Command.name == cmd.input_string)

    try:
        commands = list(query)
    except PeeweeException as e:
        pp.error(f"Error accessing the database: {e}")
        raise cappa.Exit(code=1) from e

    if not is_pattern:
        return commands

    # Match here because SQLite's regex function cannot ignore letter case
    pattern = re.compile(pattern=cmd.input_string, flags=re.IGNORECASE if cmd.regex else 0)
    return [
        command
        for command in commands
        if pattern.search(command.code if cmd.search_code else command.name)
    ]


def search_command(halp: Halp, cmd: SearchCommand) -> None:
    """Show the details of the commands that match a search.

    Explain a command that has options with mankier.com. Show the tldr page when no indexed
    command matches.

    Args:
        halp (Halp): The command line arguments that apply to every subcommand.
        cmd (SearchCommand): The arguments of this subcommand.

    Raises:
        cappa.Exit: Exit with code 0 if something was found, or with code 1 if the settings cannot
            load, no commands are indexed, the regex is invalid, nothing matches, or a request
            fails.
    """
    initialize_subcommand(halp=halp, subcommand=cmd, require_db_content=True)

    # The index and the tldr pages hold only command names, so ask mankier.com about options
    if " " in cmd.input_string and not (cmd.regex or cmd.search_code):
        try:
            description = get_mankier_description(cmd.input_string)
            explanation = get_mankier_explanation(cmd.input_string)
            pp.console().print(
                mankier_table_view(
                    command_text=cmd.input_string, description=description, explanation=explanation
                )
            )
            raise cappa.Exit(code=0)
        except errors.MankierCommandNotFoundError:
            cmd.input_string = cmd.input_string.split(" ")[0]

    commands = _find_commands(cmd)

    found_in_tldr = False
    if tldr := get_tldr_command():  # pragma: no cover
        with contextlib.suppress(sh.ErrorReturnCode):
            tldr(cmd.input_string)
            found_in_tldr = True

    if commands:
        command_detail_view(
            commands=commands, input_string=cmd.input_string, found_in_tldr=found_in_tldr
        )
        raise cappa.Exit(code=0)

    if tldr:  # pragma: no cover
        with contextlib.suppress(sh.ErrorReturnCode):
            tldr(cmd.input_string, _out=sys.stdout, _err=sys.stderr)
            raise cappa.Exit(code=0)

    pp.error(NO_COMMAND_FOUND_MESSAGE.format(search_string=cmd.input_string))
    raise cappa.Exit(code=1)
