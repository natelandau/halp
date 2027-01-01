"""Views for the indexer."""

from pathlib import Path

from nclutils import pp
from rich.markdown import Markdown
from rich.table import Table

from halper.models import IndexResult

CATEGORIES_INDEXED_LABEL = "Categories indexed"
COMMAND_INDEXED_IN_LABEL = "Command indexed in"
COMMANDS_INDEXED_IN_LABEL = "Commands indexed in"
COMMANDS_INDEXED_LABEL = "Commands indexed"
FILES_FOUND_LABEL = "Files found"
NO_CATEGORIES_FOUND_LABEL = "No categories found"


def index_command_view(result: IndexResult, *, show_all_files: bool = False) -> None:
    """Print a summary of an index run.

    Always list files without commands, which can point to a mistake in the globs.

    Args:
        result (IndexResult): What the run found.
        show_all_files (bool, optional): Also list the files that have commands. Defaults to False.
    """
    pp.console().rule("Indexing results")
    grid = Table.grid(expand=False, padding=(0, 1))
    grid.add_column()
    grid.add_column()
    grid.add_column()

    if len(result.categories) == 0:
        grid.add_row("❓", "", NO_CATEGORIES_FOUND_LABEL)
    else:
        grid.add_row("✅", f"{len(result.categories)}", CATEGORIES_INDEXED_LABEL)

    for glob_path, count in result.glob_paths.items():
        grid.add_row("📁", f"{count}", Markdown(f"{FILES_FOUND_LABEL} in `{glob_path}`"))

    for file_path, count in result.files.items():
        if count and not show_all_files:
            continue

        resolved_path = file_path.expanduser().resolve()
        file_path_display = (
            f"~/{resolved_path.relative_to(Path.home())}"
            if resolved_path.is_relative_to(Path.home())
            else file_path
        )
        label = COMMAND_INDEXED_IN_LABEL if count == 1 else COMMANDS_INDEXED_IN_LABEL
        grid.add_row(
            "🔍" if count else "🤷",
            f"[dim]{count}[/dim]",
            Markdown(markup=f"{label} `{file_path_display}`", style="dim"),
        )

    grid.add_row(
        "✅", f"[bold]{result.total_commands}[/bold]", f"[bold]{COMMANDS_INDEXED_LABEL}[/bold]"
    )

    pp.console().print(grid)
