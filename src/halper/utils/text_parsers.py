"""Text parsers utilizing Parsy used to identify commands in text files."""

import re
from collections.abc import Generator
from typing import Any

from parsy import Parser, generate, regex, string

from halper.constants import CommandType, CommentPlacement

# Define shared grammar elements for parsing.
WS = regex(r"[ \t]+").desc("whitespace")
NEWLINE = regex(r"[\n\r]+").desc("newline")
EOL = WS.optional() >> NEWLINE
QUOTE = regex(r"['\"]")  # Match either a single or double quote
COMMENT_ON_LINE = WS.optional() >> string("#") >> WS.optional() >> regex(r"[^\n\r]*")
STANDALONE_COMMENT = (
    NEWLINE.many() >> WS.optional() >> string("#") >> WS.optional() >> regex(r"[^\n\r]*")
)


def alias_parser(comment_placement: CommentPlacement) -> Parser:
    """Build a parser that extracts an alias definition.

    Match `alias NAME=VALUE`, with optional quotes around the value.

    Args:
        comment_placement: Where to look for the comment that describes the command. BEST looks
            in both places and favors the inline comment.

    Returns:
        Parser: Gives a dictionary with 'name', 'code', and 'description' keys.
    """

    @generate
    def parse_alias() -> Generator[Parser, Any, dict[str, str | None]]:
        # Grammar
        alias_identifier = WS.optional() >> regex(r"alias", flags=re.IGNORECASE) << WS
        alias_name = regex(r"[^=\s\\\$`]+") << string("=")

        # Parse
        above_comment = None
        if comment_placement in {CommentPlacement.BEST, CommentPlacement.ABOVE}:
            above_comment = yield STANDALONE_COMMENT.optional()
        else:
            yield STANDALONE_COMMENT.optional()

        yield NEWLINE.optional()

        yield alias_identifier
        name = yield alias_name

        quotation = None
        quotation = yield QUOTE.optional()

        if quotation == "'":
            value = yield regex(r"[^']+") << string("'")
        elif quotation == '"':
            value = yield regex(r'[^"]+') << string('"')
        elif quotation is None:
            value = yield regex(r"[^\s\n]+")

        inline_comment = None
        if comment_placement in {CommentPlacement.INLINE, CommentPlacement.BEST}:
            inline_comment = yield COMMENT_ON_LINE.optional()
        else:
            yield COMMENT_ON_LINE.optional()

        yield NEWLINE.optional()

        return {"name": name, "code": value, "description": inline_comment or above_comment}

    return parse_alias


def export_parser(comment_placement: CommentPlacement) -> Parser:
    """Build a parser that extracts an export definition.

    Match `export NAME=VALUE`, with optional quotes around the value.

    Args:
        comment_placement: Where to look for the comment that describes the command. BEST looks
            in both places and favors the inline comment.

    Returns:
        Parser: Gives a dictionary with 'name', 'code', and 'description' keys.
    """

    @generate
    def parse_export() -> Generator[Parser, Any, dict[str, str | None]]:
        # Grammar
        export_identifier = WS.optional() >> regex(r"export", flags=re.IGNORECASE) << WS
        export_name = regex(r"[^=\s\"'\$\\`]+") << string("=")

        # Parse
        yield NEWLINE.optional()

        above_comment = None
        if comment_placement in {CommentPlacement.BEST, CommentPlacement.ABOVE}:
            above_comment = yield STANDALONE_COMMENT.optional()
        else:
            yield STANDALONE_COMMENT.optional()

        yield NEWLINE.optional()

        yield export_identifier
        name = yield export_name

        quotation = None
        quotation = yield QUOTE.optional()
        if quotation == "'":
            value = yield regex(r"[^']+") << string("'")
        elif quotation == '"':
            value = yield regex(r'[^"]+') << string('"')
        else:
            value = yield regex(r"[^\s\n]+")

        inline_comment = None
        if comment_placement in {CommentPlacement.INLINE, CommentPlacement.BEST}:
            inline_comment = yield COMMENT_ON_LINE.optional()
        else:
            yield COMMENT_ON_LINE.optional()

        yield NEWLINE.optional()

        return {"name": name, "code": value, "description": inline_comment or above_comment}

    return parse_export


def function_parser(comment_placement: CommentPlacement) -> Parser:
    """Build a parser that extracts a function definition.

    Match an optional `function` keyword, the name, the arguments, and the body in braces.

    Args:
        comment_placement: Where to look for the comment that describes the command. BEST looks
            in both places and favors the inline comment.

    Returns:
        Parser: Gives a dictionary with 'name', 'args', 'code', and 'description' keys.
    """

    @generate
    def parse_function() -> Generator[Parser, Any, dict[str, str | None]]:
        # Grammar
        func_identifier = (
            WS.optional() >> regex(r"func(tion)?", flags=re.IGNORECASE).optional() << WS
        )
        func_name = WS.optional() >> regex(r"[\w-]+") << string("(")
        func_args = regex(r"[^)]*") << string(")")
        func_start = string("{")
        func_body = regex(r".*?(?=[\s\n]\})", flags=re.DOTALL)
        func_end = regex(r"[\s]\}")

        # Parse
        above_comment = None
        if comment_placement in {CommentPlacement.BEST, CommentPlacement.ABOVE}:
            above_comment = yield STANDALONE_COMMENT.optional()
        else:
            yield STANDALONE_COMMENT.optional()

        yield NEWLINE.optional()

        yield func_identifier.optional()
        name = yield func_name
        args = yield func_args
        yield regex(r"[\s]+").optional()
        yield func_start
        body = yield func_body

        inline_comment = None
        if comment_placement in {CommentPlacement.INLINE, CommentPlacement.BEST}:
            inline_comment = parse_function_body_comment.parse(body)

        yield func_end

        return {
            "name": name,
            "args": args,
            "code": body,
            "description": inline_comment or above_comment,
        }

    return parse_function


@generate
def parse_function_body_comment() -> Generator[Parser, Any, str | None]:
    """Parse a string to extract a comment from a function body.

    Looks for a comment within a function body and returns it.

    Returns:
        str | None: The comment found in the function body, or None if it has no comment.
    """
    # Grammar
    structured_start = (
        regex(r"desc(ription)?", flags=re.IGNORECASE)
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

    any_further_text = regex(r".*", flags=re.DOTALL)

    comment = yield comment.optional()
    yield any_further_text

    return comment


def file_parser(comment_placement: CommentPlacement) -> Parser:
    """Build a parser that extracts the next alias, export, or function in a file.

    Skip every line that does not start a command. Apply `.many()` to read a whole file.

    Args:
        comment_placement: Where to look for the comment that describes the command. BEST looks
            in both places and favors the inline comment.

    Returns:
        Parser: Gives the command's dictionary, with a 'command_type' key added.
    """
    alias = alias_parser(comment_placement)
    export = export_parser(comment_placement)
    function = function_parser(comment_placement)

    @generate
    def parse_file() -> Generator[Parser, Any, dict[str, str | CommandType]]:
        # Grammar

        # Match any line that does not start with 'alias', 'export', or 'function' and does not contain a function definition
        not_alias = regex(r"(?!([ \t]*#.*?[\n\r])?[ \t]*alias)", flags=re.IGNORECASE).desc(
            "not_alias"
        )
        not_export = regex(
            r"(?!([ \t]*#.*?[\n\r])?[ \t]*export [\w-]+=)", flags=re.IGNORECASE
        ).desc("not_export")
        not_function = regex(
            r"(?!([ \t]*#.*?[\n\r])?[ \t]*(func(tion)? )?[\w-]+\(\))", flags=re.IGNORECASE
        ).desc("not_function")
        non_matching_line = (
            WS.optional() >> (not_alias + not_export + not_function) << regex(r".*") << NEWLINE
        ).desc("non_matching_line")

        # Parse
        yield non_matching_line.many().optional()
        yield NEWLINE.optional()

        # Find matching commands
        parser_results: tuple[CommandType, dict[str, str | CommandType]] | None = (
            yield alias.tag(CommandType.ALIAS)
            | export.tag(CommandType.EXPORT)
            | function.tag(CommandType.FUNCTION)
        )

        # Add the tag to the result dictionary
        if parser_results is None:
            msg = "Parser results should not be None"
            raise ValueError(msg)

        result: dict[str, str | CommandType] = parser_results[1]
        result["command_type"] = parser_results[0]

        yield non_matching_line.many().optional()
        yield NEWLINE.optional()

        return result

    return parse_file
