"""Unhide subcommand."""

import cappa
from nclutils import pp

from halper.halp import EXITING_MESSAGE, Halp, UnhideCommand

from .helpers import initialize_subcommand, set_commands_hidden


def unhide_command(halp: Halp, cmd: UnhideCommand) -> None:
    """Show hidden commands in lists and search results again.

    Args:
        halp (Halp): The command line arguments that apply to every subcommand.
        cmd (UnhideCommand): The arguments of this subcommand.

    Raises:
        cappa.Exit: Exit with code 0 when done, or with code 1 if the settings cannot load or an
            ID is invalid.
    """
    initialize_subcommand(halp=halp, subcommand=cmd, require_db_content=False)

    try:
        set_commands_hidden(command_ids=cmd.commands, hidden=False)
    except cappa.Exit:
        pp.info(EXITING_MESSAGE)
        raise

    pp.info(":rocket: Done!")
    raise cappa.Exit(code=0)
