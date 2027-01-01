"""Index subcommand."""

import cappa

from halper.constants import PrintLevel
from halper.controllers import Indexer
from halper.halp import Halp, IndexCommand
from halper.views import index_command_view

from .helpers import initialize_subcommand


def index_command(halp: Halp, cmd: IndexCommand) -> None:
    """Index the commands in the configured files, and print what was found.

    Args:
        halp (Halp): The command line arguments that apply to every subcommand.
        cmd (IndexCommand): The arguments of this subcommand.

    Raises:
        cappa.Exit: Exit with code 0 when done, or with code 1 if the settings cannot load or no
            files match the configured globs.
    """
    config = initialize_subcommand(halp=halp, subcommand=cmd)

    indexer = Indexer(config=config, rebuild=cmd.rebuild)
    indexer.do_index()
    index_command_view(result=indexer.result, show_all_files=halp.verbosity != PrintLevel.INFO)

    raise cappa.Exit(code=0)
