"""Text parsers utilizing Parsy used to identify commands in text files."""

import re
from collections.abc import Generator
from typing import Any

from parsy import Parser, generate, regex, string

from halper.constants import CommandType, CommentPlacement
from halper.models import ParsedCommand, ParsedFile

WS = regex(r"[ \t]+").desc("whitespace")
NEWLINE = regex(r"[\n\r]+").desc("newline")
QUOTE = regex(r"['\"]")
COMMENT_ON_LINE = WS.optional() >> string("#") >> WS.optional() >> regex(r"[^\n\r]*")
STANDALONE_COMMENT = NEWLINE.many() >> COMMENT_ON_LINE


def _choose_description(
    comment_placement: CommentPlacement, *, above: str | None, inline: str | None
) -> str | None:
    """Choose the comment that describes a command, from the two places that can hold one."""
    if comment_placement is CommentPlacement.ABOVE:
        return above
    if comment_placement is CommentPlacement.INLINE:
        return inline or None
    return inline or above


def _assignment_parser(
    *, keyword: CommandType, name_pattern: str, comment_placement: CommentPlacement
) -> Parser:
    """Build a parser for `KEYWORD NAME=VALUE`, the form that aliases and exports share.

    Args:
        keyword: The type of command to match. Its value is the keyword in the file.
        name_pattern: Regex for the characters that a name can have.
        comment_placement: Where to look for the comment that describes the command.

    Returns:
        Parser: Gives a `ParsedCommand`.
    """

    @generate
    def parse_assignment() -> Generator[Parser, Any, ParsedCommand]:
        # Grammar
        identifier = WS.optional() >> regex(exp=keyword.value, flags=re.IGNORECASE) << WS
        assignment_name = regex(name_pattern) << string("=")

        # Parse
        above_comment = yield STANDALONE_COMMENT.optional()

        yield NEWLINE.optional()

        yield identifier
        name = yield assignment_name

        quotation = yield QUOTE.optional()
        if quotation == "'":
            value = yield regex(r"[^']+") << string("'")
        elif quotation == '"':
            value = yield regex(r'[^"]+') << string('"')
        else:
            value = yield regex(r"[^\s\n]+")

        inline_comment = yield COMMENT_ON_LINE.optional()

        yield NEWLINE.optional()

        return ParsedCommand(
            name=name,
            code=value,
            description=_choose_description(
                comment_placement=comment_placement, above=above_comment, inline=inline_comment
            ),
            command_type=keyword,
        )

    return parse_assignment


def alias_parser(comment_placement: CommentPlacement) -> Parser:
    """Build a parser that extracts an alias definition.

    Match `alias NAME=VALUE`, with optional quotes around the value.

    Args:
        comment_placement: Where to look for the comment that describes the command. BEST looks
            in both places and favors the inline comment.

    Returns:
        Parser: Gives a `ParsedCommand`.
    """
    return _assignment_parser(
        keyword=CommandType.ALIAS,
        name_pattern=r"[^=\s\\\$`]+",
        comment_placement=comment_placement,
    )


def export_parser(comment_placement: CommentPlacement) -> Parser:
    """Build a parser that extracts an export definition.

    Match `export NAME=VALUE`, with optional quotes around the value.

    Args:
        comment_placement: Where to look for the comment that describes the command. BEST looks
            in both places and favors the inline comment.

    Returns:
        Parser: Gives a `ParsedCommand`.
    """
    return _assignment_parser(
        keyword=CommandType.EXPORT,
        name_pattern=r"[^=\s\"'\$\\`]+",
        comment_placement=comment_placement,
    )


def function_parser(comment_placement: CommentPlacement) -> Parser:
    """Build a parser that extracts a function definition.

    Match an optional `function` keyword, the name, the arguments, and the body in braces.

    Args:
        comment_placement: Where to look for the comment that describes the command. BEST looks
            in both places and favors the inline comment.

    Returns:
        Parser: Gives a `ParsedCommand`. The arguments are not part of it.
    """

    @generate
    def parse_function() -> Generator[Parser, Any, ParsedCommand]:
        # Grammar
        func_identifier = (
            WS.optional() >> regex(exp=r"func(tion)?", flags=re.IGNORECASE).optional() << WS
        )
        func_name = WS.optional() >> regex(r"[\w-]+") << string("(")
        func_args = regex(r"[^)]*") << string(")")
        func_start = string("{")
        func_body = regex(exp=r".*?(?=[\s\n]\})", flags=re.DOTALL)
        func_end = regex(r"[\s]\}")

        # Parse
        above_comment = yield STANDALONE_COMMENT.optional()

        yield NEWLINE.optional()

        yield func_identifier.optional()
        name = yield func_name
        yield func_args
        yield regex(r"[\s]+").optional()
        yield func_start
        body = yield func_body

        inline_comment = parse_function_body_comment.parse(body)

        yield func_end

        return ParsedCommand(
            name=name,
            code=body,
            description=_choose_description(
                comment_placement=comment_placement, above=above_comment, inline=inline_comment
            ),
            command_type=CommandType.FUNCTION,
        )

    return parse_function


@generate
def parse_function_body_comment() -> Generator[Parser, Any, str | None]:
    """Parse a string to extract a comment from a function body.

    Accept a comment only before the first line of code. Leave out a `DESC:` label.

    Returns:
        str | None: The comment found in the function body, or None if it has no comment.
    """
    # Grammar
    structured_start = (
        regex(exp=r"desc(ription)?", flags=re.IGNORECASE)
        << WS.optional()
        << regex(r"[-:=]")
        << WS.optional()
    )
    comment = (
        NEWLINE.many()
        >> WS.optional()
        >> string("#")
        >> WS.optional()
        >> structured_start.optional()
        >> regex(r"[^\n\r]*")
    )

    any_further_text = regex(exp=r".*", flags=re.DOTALL)

    comment = yield comment.optional()
    yield any_further_text

    return comment


def file_parser(comment_placement: CommentPlacement) -> Parser:
    """Build a parser that extracts every alias, export, and function in a file.

    Skip only the line itself when a line looks like a command but cannot be read, so the other
    commands in the file are still found.

    Args:
        comment_placement: Where to look for the comment that describes the command. BEST looks
            in both places and favors the inline comment.

    Returns:
        Parser: Gives a `ParsedFile`.
    """
    command = (
        alias_parser(comment_placement)
        | export_parser(comment_placement)
        | function_parser(comment_placement)
    )

    not_alias = regex(exp=r"(?!([ \t]*#.*?[\n\r])?[ \t]*alias)", flags=re.IGNORECASE)
    not_export = regex(exp=r"(?!([ \t]*#.*?[\n\r])?[ \t]*export [\w-]+=)", flags=re.IGNORECASE)
    not_function = regex(
        exp=r"(?!([ \t]*#.*?[\n\r])?[ \t]*(func(tion)? )?[\w-]+\(\))", flags=re.IGNORECASE
    )
    # Never match an empty string, which would repeat forever at the end of the file
    line = regex(r"[^\n\r]*[\n\r]+|[^\n\r]+")
    other_line = not_alias >> not_export >> not_function >> line.result(None)

    # The order matters: a line is unreadable only after every command parser rejects it
    return (other_line | command | line).many().map(_collect_file_contents)


def _collect_file_contents(contents: list[ParsedCommand | str | None]) -> ParsedFile:
    """Separate the commands in a file from the lines that could not be read as one."""
    lines = (item.strip() for item in contents if isinstance(item, str))
    return ParsedFile(
        commands=tuple(item for item in contents if isinstance(item, ParsedCommand)),
        # The comment above an unreadable line is skipped with it, but is not a problem itself
        unreadable_lines=tuple(line for line in lines if not line.startswith("#")),
    )
