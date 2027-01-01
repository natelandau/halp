"""Hide subcommand."""

import cappa
from nclutils import pp

from halper.halp import Halp, HideCommand

from .helpers import initialize_subcommand, set_commands_hidden


def hide_command(halp: Halp, cmd: HideCommand) -> None:
    """Hide subcommand."""
    initialize_subcommand(halp=halp, subcommand=cmd, require_db_content=False)

    set_commands_hidden(command_ids=cmd.commands, hidden=True)

    pp.info("Done!")
    raise cappa.Exit(code=0)
