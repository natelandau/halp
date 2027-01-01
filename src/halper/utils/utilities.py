"""Utility functions."""

import sh


def pluralize(noun: str, count: int) -> str:
    """Match a noun to a count so displayed totals read naturally.

    Args:
        noun (str): Singular noun that forms its plural by adding "s".
        count (int): Number of items the noun describes.

    Returns:
        str: The noun unchanged for a count of 1, otherwise its plural.

    Example:
        >>> [pluralize("command", count) for count in (0, 1, 2)]
        ['commands', 'command', 'commands']
    """
    return noun if count == 1 else f"{noun}s"


def strip_last_two_lines(multiline_string: str) -> str:
    r"""Remove the last two lines from a multiline string.

    Split a multiline string into lines, remove the last two lines, and rejoin the remaining lines. This is particularly useful when processing man pages or command output that contains unwanted footer information or trailing metadata.

    Args:
        multiline_string (str): The input string containing multiple lines of text.

    Returns:
        str: The processed string with the last two lines removed, joined with newlines.

    Example:
        >>> text = "Line 1\nLine 2\nFooter\nMetadata"
        >>> strip_last_two_lines(text)
        'Line 1\nLine 2'
    """
    # Split the string into lines
    lines = multiline_string.splitlines()

    # Remove the last line and rejoin the remaining lines
    return "\n".join(lines[:-2])


def get_tldr_command() -> sh.Command | None:  # pragma: no cover
    """Get a configured 'tldr' command for displaying command documentation.

    Attempt to locate and configure the tldr command-line tool for displaying simplified man pages. The returned command is pre-configured with the quiet flag (-q) to reduce noise in the output. This function enables integration with the tldr documentation system as a fallback when local command documentation is not available.

    Returns:
        sh.Command | None: A configured sh.Command instance for the tldr command if available on the system, None if tldr is not installed or cannot be found.
    """
    try:
        tldr_path = sh.which("tldr").strip()
        return sh.Command(tldr_path).bake("-q")
    except sh.ErrorReturnCode:
        return None
    except sh.CommandNotFound:
        return None
