"""Search subcommand."""

import contextlib
import sys

import cappa
import sh
from nclutils import pp
from peewee import PeeweeException, fn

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


def search_command(halp: Halp, cmd: SearchCommand) -> None:
    """Show the details of the commands that match a search.

    Explain a command that has options with mankier.com. Show the tldr page when no indexed
    command matches.

    Args:
        halp (Halp): The command line arguments that apply to every subcommand.
        cmd (SearchCommand): The arguments of this subcommand.

    Raises:
        cappa.Exit: Exit with code 0 if something was found, or with code 1 if the settings cannot
            load, no commands are indexed, nothing matches, or a request fails.
    """
    initialize_subcommand(halp=halp, subcommand=cmd, require_db_content=True)

    # The index and the tldr pages hold only command names, so ask mankier.com about options
    if " " in cmd.input_string:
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
            (cmd.input_string) = cmd.input_string.split(" ")[0]

    if cmd.regex or cmd.search_code:
        search_field = Command.code if cmd.search_code else Command.name
        is_match = fn.REGEXP(cmd.input_string, search_field)
    else:
        is_match = Command.name == cmd.input_string

    try:
        db_commands = Command.select().where(is_match, Command.hidden == cmd.show_hidden)
    except PeeweeException as e:
        pp.error(f"Error accessing the database: {e}")
        raise cappa.Exit(code=1) from e

    found_in_tldr = False
    if tldr := get_tldr_command():  # pragma: no cover
        with contextlib.suppress(sh.ErrorReturnCode):
            tldr(cmd.input_string)
            found_in_tldr = True

    if db_commands:
        command_detail_view(
            commands=list(db_commands), input_string=cmd.input_string, found_in_tldr=found_in_tldr
        )
        raise cappa.Exit(code=0)

    if tldr:  # pragma: no cover
        with contextlib.suppress(sh.ErrorReturnCode):
            tldr(cmd.input_string, _out=sys.stdout, _err=sys.stderr)
            raise cappa.Exit(code=0)

    pp.error(NO_COMMAND_FOUND_MESSAGE.format(search_string=cmd.input_string))
    raise cappa.Exit(code=1)
