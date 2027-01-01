"""Config subcommand."""

import json
import re
from pathlib import Path

import cappa
from nclutils import pp
from nclutils.fs import copy_file
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Confirm, Prompt

from halper import constants
from halper.config import find_regex_error
from halper.constants import DEFAULT_CONFIG_PATH
from halper.halp import ConfigCommand, Halp

from .helpers import prepare_subcommand


def get_file_glob() -> str:
    """Prompt user for a file glob pattern and validate it exists.

    Repeatedly prompts the user to enter a file glob pattern until a valid one is provided. The function validates that the base path exists before accepting the input.

    Returns:
        str: A validated file glob pattern with expanded user path. For example:
            '/home/user/.config/**/*.sh' or '/home/user/dotfiles/bashrc'

    Note:
        This function is used during config setup to specify which files should be indexed for commands.
        It handles both direct file paths and glob patterns with wildcards.
    """
    glob_prompt = "Path or file glob for your dotfiles"
    while True:
        user_file_glob = Prompt.ask(glob_prompt)
        if not user_file_glob:
            pp.error("Please enter a path or file glob for your dotfiles.")
            continue

        split_path = re.split(r"(\*)", user_file_glob)
        add_slash = split_path[0].endswith("/")
        path_to_check = Path(split_path[0]).expanduser().resolve()

        if not path_to_check.exists():
            pp.error(f"{path_to_check} does not exist. Please enter a valid path or glob.")
            continue

        return f"{path_to_check}{'/' if add_slash else ''}{''.join(split_path[1:])}"


def get_regex(prompt: str) -> str:
    """Prompt until the user gives a regex that compiles, so the saved config file can load.

    Args:
        prompt: The text that asks for the regex.

    Returns:
        str: The regex, or an empty string if the user gave none.
    """
    while True:
        text = Prompt.ask(prompt)
        error = find_regex_error(text)
        if error is None:
            return text
        pp.error(f"'{text}' is invalid; expected a valid regex ({error})")


def display_section_panel(title: str, content: str, width: int = 100) -> None:
    """Display a rich panel containing markdown formatted content.

    Create and display a panel with a title and markdown content using Rich's Panel and Markdown components.

    Args:
        title (str): The title text to display at the top of the panel
        content (str): The markdown formatted content to display inside the panel
        width (int, optional): The width of the panel in characters. Defaults to 100.

    Note:
        This function is used to display sections of help text and prompts during the interactive
        configuration process. The markdown content will be rendered with proper formatting.
    """
    panel = Panel(Markdown(content), width=width, title=title)
    pp.console().print("\n", panel)


def get_config_input() -> tuple[list[str], str, str, str]:
    """Get user input to configure halp settings interactively.

    Prompts the user for configuration values through a series of interactive prompts with
    explanatory panels. Collects settings for file locations, exclusion patterns, and comment
    parsing preferences.

    Returns:
        tuple[list[str], str, str, str]: A tuple containing:
            - file_globs: List of file glob patterns pointing to files to index
            - file_exclude_regex: Regex pattern for excluding files from indexing
            - command_name_ignore_regex: Regex pattern for excluding specific commands
            - comment_placement: How to parse command descriptions ("best", "above", or "inline")

    Note:
        Use this function when setting up halp's configuration for the first time or when
        updating configuration interactively. The function provides detailed help text and
        validation for each setting to ensure valid configuration.
    """
    # File glob section
    display_section_panel(
        "Location of dotfiles",
        """
**First, we need to tell halp where to find your the file(s) containing your dotfiles which will be indexed.**

You can use globs to match files. For example, `~/.config/dotfiles/**/*.sh` will match all `.sh` files in the `~/.config/dotfiles` directory and all subdirectories.
        """,
    )
    file_globs = [get_file_glob()]

    # Exclude files section
    display_section_panel(
        "Exclude files",
        "[bold]If you added a glob pattern, you can add a regex of files to exclude from the indexer.[/bold]\n[dim]Leave blank if not needed.[/dim]",
    )
    file_exclude_regex = get_regex("Regex of files to exclude")

    # Exclude commands section
    display_section_panel(
        "Exclude commands",
        "[bold]If there are specific commands within your indexed files that you want to exclude, write a regex to exclude them here.[/bold]\n[dim]Leave blank if not needed.[/dim]",
    )
    command_name_ignore_regex = get_regex("Regex of commands to exclude")

    # Comment placement section
    display_section_panel(
        "Comment placement",
        """
**Halp will try it's best to find comments associated with your commands and use them as descriptions.**

- **BEST**: Halp will try to find the best comment placement for your commands.
- **ABOVE**: Halp will find comments above your commands.
  ```shell
  # Description
  alias ll='ls -la'
  ```
- **INLINE**: Halp will find comments inline with your commands.
  ```shell
  alias ll='ls -la' # Description
  ```
""",
    )
    comment_placement = Prompt.ask(
        "Comment placement", choices=["best", "above", "inline"], default="best"
    )

    return file_globs, file_exclude_regex, command_name_ignore_regex, comment_placement


def _render_toml_string(text: str) -> str:
    """Render text as TOML, in single quotes when possible so regex backslashes stay readable."""
    if "'" not in text and text.isprintable():
        return f"'{text}'"
    # JSON leaves the delete character as it is, but TOML does not accept it
    return json.dumps(text, ensure_ascii=False).replace("\x7f", "\\u007f")


def render_settings(
    *,
    file_globs: list[str],
    file_exclude_regex: str,
    command_name_ignore_regex: str,
    comment_placement: str,
) -> dict[str, str]:
    """Render the user's answers as lines of TOML, to preview them and to save them.

    Args:
        file_globs: Paths or globs of the files to index.
        file_exclude_regex: Regex for files to leave out of the index.
        command_name_ignore_regex: Regex for command names to leave out of the index.
        comment_placement: Where comments that describe commands are.

    Returns:
        dict[str, str]: A `NAME = VALUE` line for each setting name.
    """
    globs = ", ".join(_render_toml_string(file_glob) for file_glob in file_globs)
    values = {
        "file_globs": f"[{globs}]",
        "file_exclude_regex": _render_toml_string(file_exclude_regex),
        "command_name_ignore_regex": _render_toml_string(command_name_ignore_regex),
        "comment_placement": _render_toml_string(comment_placement),
    }
    return {name: f"{name} = {value}" for name, value in values.items()}


def update_config_file(setting_lines: dict[str, str]) -> None:
    """Save settings to the user's config file, and keep its comments.

    Args:
        setting_lines: The new line for each setting name, from `render_settings`.

    Raises:
        ValueError: If the file does not have exactly one line for a setting.
    """
    text = constants.USER_CONFIG_PATH.read_text(encoding="utf-8")
    for name, line in setting_lines.items():
        # A function keeps backslashes in the user's regex from being read as escapes
        text, count = re.subn(
            rf"^{name}\s*=.*$", lambda _, line=line: line, text, flags=re.MULTILINE
        )
        if count != 1:
            msg = f"Found {count} lines for `{name}` in {constants.USER_CONFIG_PATH}; expected 1"
            raise ValueError(msg)
    constants.USER_CONFIG_PATH.write_text(text, encoding="utf-8")


def config_command(halp: Halp, cmd: ConfigCommand) -> None:
    """Create or update the halp configuration file interactively or non-interactively.

    Guides users through creating a new configuration file by prompting for file locations to index, exclusion patterns, and comment parsing preferences. Can also create an empty config file in non-interactive mode.

    Args:
        halp (Halp): The main application instance containing global settings
        cmd (ConfigCommand): The config subcommand instance with interactive flag

    Raises:
        cappa.Exit: Exit with code 0 if user cancels or after successful config creation

    Note:
        Use this command to set up halp for first time use or to reconfigure settings. The interactive mode provides helpful explanations and validation, while non-interactive mode creates an empty config file that can be manually edited.
    """
    # Load no settings, so this command can replace a config file that is broken
    prepare_subcommand(halp=halp, subcommand=cmd)

    if constants.USER_CONFIG_PATH.exists() and not Confirm.ask(
        f"Configuration file already exists: {constants.USER_CONFIG_PATH}\nOverwrite?"
    ):
        pp.info("Exiting...")
        raise cappa.Exit(code=0)

    # Handle non-interactive mode
    if not cmd.interactive:
        constants.USER_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        copy_file(DEFAULT_CONFIG_PATH, constants.USER_CONFIG_PATH)
        pp.info(
            f":rocket: Empty configuration created. Edit before continuing: {constants.USER_CONFIG_PATH}"
        )
        raise cappa.Exit(code=0)

    pp.header("Create new configuration file")
    try:
        file_globs, file_exclude_regex, command_name_ignore_regex, comment_placement = (
            get_config_input()
        )
        setting_lines = render_settings(
            file_globs=file_globs,
            file_exclude_regex=file_exclude_regex,
            command_name_ignore_regex=command_name_ignore_regex,
            comment_placement=comment_placement,
        )

        preview = "\n".join(setting_lines.values())
        display_section_panel("Completed Configuration", f"```toml\n{preview}\n```")

        if not Confirm.ask("Save configuration?"):
            pp.info("Exiting...")
            raise cappa.Exit(code=0)

        # Create and update config file
        constants.USER_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        copy_file(DEFAULT_CONFIG_PATH, constants.USER_CONFIG_PATH, console=pp.console())
        update_config_file(setting_lines)

        pp.info(f"\n:rocket: Config created successfully: {constants.USER_CONFIG_PATH}")
        raise cappa.Exit(code=0)

    except KeyboardInterrupt as e:
        pp.error("\nExiting...")
        raise cappa.Exit(code=0) from e
