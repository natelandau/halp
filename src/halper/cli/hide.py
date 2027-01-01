"""Hide subcommand."""

import cappa
from nclutils import pp

from halper.halp import Halp, HideCommand

from .helpers import initialize_subcommand, set_commands_hidden


def hide_command(halp: Halp, cmd: HideCommand) -> None:
    """Hide commands from lists and search results.

    Args:
        halp (Halp): The command line arguments that apply to every subcommand.
        cmd (HideCommand): The arguments of this subcommand.

    Raises:
        cappa.Exit: Exit with code 0 when done, or with code 1 if the settings cannot load or an
            ID is invalid.
    """
    initialize_subcommand(halp=halp, subcommand=cmd, require_db_content=False)

    set_commands_hidden(command_ids=cmd.commands, hidden=True)

    pp.info("Done!")
    raise cappa.Exit(code=0)
