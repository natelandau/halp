# type: ignore
"""Test the text parsers which use Parsy."""

from textwrap import dedent

import pytest

from halper.constants import CommandType, CommentPlacement
from halper.models import ParsedCommand
from halper.utils.text_parsers import alias_parser, export_parser, file_parser, function_parser

SAMPLE_FILE = """

# This is a sample document containing
# 3 exports
# 3 functions
# 3 aliases

    # comment above
    EXPORT PATH=one

# comment above
alias one='one'

some other text

# comment above
one() {
    # comment inline
    builtin cd "$@" || return 1
    ll
}


export TEXT="two" # comment inline

    # comment above
    function two() {
        echo "Hello World";
    }

    alias ls='two' # comment inline [arg]

function three() {echo "Hello World"; }

alias ls='three'
test

    export PATH=$PATH:/usr/local/bin

Lorem ipsum dolor sit amet, consectetur adipisicing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.

"""


@pytest.mark.parametrize(
    ("comment_placement", "input", "return_value"),
    [
        # CommentPlacement.BEST
        (
            "best",
            "     ALIAS ls='ls -l'\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description=None,
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "best",
            'alias ls="ls -l"\n',
            ParsedCommand(
                name="ls",
                code="ls -l",
                description=None,
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "best",
            "alias ls='ls -l' # comment is [here]\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description="comment is [here]",
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "best",
            "# comment 1\n    alias ls='ls -l' # comment 2\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description="comment 2",
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "best",
            " # comment is here\nalias ls='ls -l'\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description="comment is here",
                command_type=CommandType.ALIAS,
            ),
        ),
        # CommentPlacement.ABOVE
        (
            "above",
            "     ALIAS ls='ls -l'\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description=None,
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "above",
            'alias ls="ls -l"\n',
            ParsedCommand(
                name="ls",
                code="ls -l",
                description=None,
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "above",
            "alias ls='ls -l' # comment is here\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description=None,
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "above",
            "# comment 1\n    alias ls='ls -l' # comment 2\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description="comment 1",
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "above",
            " # comment is here\nalias ls='ls -l'\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description="comment is here",
                command_type=CommandType.ALIAS,
            ),
        ),
        # CommentPlacement.INLINE
        (
            "inline",
            "     ALIAS ls='ls -l'\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description=None,
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "inline",
            'alias ls="ls -l"\n',
            ParsedCommand(
                name="ls",
                code="ls -l",
                description=None,
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "inline",
            "alias ls='ls -l' # comment is here\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description="comment is here",
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "inline",
            "# comment 1\n    alias ls='ls -l' # comment 2\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description="comment 2",
                command_type=CommandType.ALIAS,
            ),
        ),
        (
            "inline",
            " # comment is here\nalias ls='ls -l'\n",
            ParsedCommand(
                name="ls",
                code="ls -l",
                description=None,
                command_type=CommandType.ALIAS,
            ),
        ),
    ],
)
@pytest.mark.no_db
def test_parse_alias(comment_placement, input, return_value) -> None:
    """Verify that alias parsing handles different comment placements correctly."""
    # When: Parse the alias definition
    result = alias_parser(CommentPlacement(comment_placement)).parse(input)

    # Then: Verify parsed output matches expected structure
    assert result == return_value


@pytest.mark.parametrize(
    ("comment_placement", "input", "return_value"),
    [
        # CommentPlacement.BEST
        (
            "best",
            "  export PATH=$PATH:/usr/local/bin\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description=None,
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "best",
            'export PATH="$PATH:/usr/local/bin"\n',
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description=None,
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "best",
            "export PATH='$PATH:/usr/local/bin' # comment is here\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description="comment is here",
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "best",
            "# comment 1\nexport PATH='$PATH:/usr/local/bin'\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description="comment 1",
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "best",
            "# comment 1\nexport PATH='$PATH:/usr/local/bin' # comment 2\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description="comment 2",
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "best",
            "\n\n# comment 1\n\nexport PATH='$PATH:/usr/local/bin'\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description="comment 1",
                command_type=CommandType.EXPORT,
            ),
        ),
        # CommentPlacement.ABOVE
        (
            "above",
            "  export PATH=$PATH:/usr/local/bin\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description=None,
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "above",
            'export PATH="$PATH:/usr/local/bin"\n',
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description=None,
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "above",
            "export PATH='$PATH:/usr/local/bin' # comment is here\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description=None,
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "above",
            "# comment 1\nexport PATH='$PATH:/usr/local/bin'\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description="comment 1",
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "above",
            "# comment 1\nexport PATH='$PATH:/usr/local/bin' # comment 2\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description="comment 1",
                command_type=CommandType.EXPORT,
            ),
        ),
        # CommentPlacement.INLINE
        (
            "inline",
            "  export PATH=$PATH:/usr/local/bin\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description=None,
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "inline",
            'export PATH="$PATH:/usr/local/bin"\n',
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description=None,
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "inline",
            "export PATH='$PATH:/usr/local/bin' # comment 1\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description="comment 1",
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "inline",
            "# comment 1\nexport PATH='$PATH:/usr/local/bin'\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description=None,
                command_type=CommandType.EXPORT,
            ),
        ),
        (
            "inline",
            "# comment 1\nexport PATH='$PATH:/usr/local/bin' # comment 2\n",
            ParsedCommand(
                name="PATH",
                code="$PATH:/usr/local/bin",
                description="comment 2",
                command_type=CommandType.EXPORT,
            ),
        ),
    ],
)
@pytest.mark.no_db
def test_parse_export(comment_placement, input, return_value) -> None:
    """Verify that export statements are parsed according to configured comment placement rules."""
    # When: Parse an export statement with comments in various positions
    result = export_parser(CommentPlacement(comment_placement)).parse(input)

    # Then: Ensure the parser extracts the correct name, value and description based on comment placement
    assert result == return_value


@pytest.mark.parametrize(
    ("comment_placement", "input", "return_value"),
    [
        # CommentPlacement.BEST
        (
            "best",
            'func foo() {echo "foo ${bar:-default}" }',
            ParsedCommand(
                name="foo",
                code='echo "foo ${bar:-default}"',
                description=None,
                command_type=CommandType.FUNCTION,
            ),
        ),
        (
            "best",
            '   function foo()\n{echo "Hello World"; }',
            ParsedCommand(
                name="foo",
                code='echo "Hello World";',
                description=None,
                command_type=CommandType.FUNCTION,
            ),
        ),
        (
            "best",
            'foo(one, two) {echo "Hello World"\n}',
            ParsedCommand(
                name="foo",
                code='echo "Hello World"',
                description=None,
                command_type=CommandType.FUNCTION,
            ),
        ),
        (
            "best",
            '# comment 1\n  foo() \n{\necho "Hello World"\n\n}',
            ParsedCommand(
                name="foo",
                code='\necho "Hello World"\n',
                description="comment 1",
                command_type=CommandType.FUNCTION,
            ),
        ),
        (
            "best",
            'foo() {\n# comment 1\necho "Hello World"\n\n}',
            ParsedCommand(
                name="foo",
                code='\n# comment 1\necho "Hello World"\n',
                description="comment 1",
                command_type=CommandType.FUNCTION,
            ),
        ),
        (
            "best",
            '# comment 1\n  foo() \n{\n# comment 2\necho "Hello World"\n\n}',
            ParsedCommand(
                name="foo",
                code='\n# comment 2\necho "Hello World"\n',
                description="comment 2",
                command_type=CommandType.FUNCTION,
            ),
        ),
        # CommentPlacement.ABOVE
        (
            "above",
            '# comment 1\n  foo() \n{\necho "Hello World"\n\n}',
            ParsedCommand(
                name="foo",
                code='\necho "Hello World"\n',
                description="comment 1",
                command_type=CommandType.FUNCTION,
            ),
        ),
        (
            "above",
            'foo() {\n# comment 1\necho "Hello World"\n\n}',
            ParsedCommand(
                name="foo",
                code='\n# comment 1\necho "Hello World"\n',
                description=None,
                command_type=CommandType.FUNCTION,
            ),
        ),
        (
            "above",
            '# comment 1\n  foo() \n{\n# comment 2\necho "Hello World"\n\n}',
            ParsedCommand(
                name="foo",
                code='\n# comment 2\necho "Hello World"\n',
                description="comment 1",
                command_type=CommandType.FUNCTION,
            ),
        ),
        # CommentPlacement.INLINE
        (
            "inline",
            '# comment 1\n  foo() \n{\necho "Hello World"\n\n}',
            ParsedCommand(
                name="foo",
                code='\necho "Hello World"\n',
                description=None,
                command_type=CommandType.FUNCTION,
            ),
        ),
        (
            "inline",
            'foo() {\n# comment 1\necho "Hello World"\n\n}',
            ParsedCommand(
                name="foo",
                code='\n# comment 1\necho "Hello World"\n',
                description="comment 1",
                command_type=CommandType.FUNCTION,
            ),
        ),
        (
            "inline",
            '# comment 1\n  foo() \n{\n# comment 2\necho "Hello World"\n\n}',
            ParsedCommand(
                name="foo",
                code='\n# comment 2\necho "Hello World"\n',
                description="comment 2",
                command_type=CommandType.FUNCTION,
            ),
        ),
    ],
)
@pytest.mark.no_db
def test_parse_function(comment_placement, input, return_value) -> None:
    """Verify that function parsing extracts descriptions from comments based on configured placement."""
    # When: Parse a function definition with comments in various locations
    result = function_parser(CommentPlacement(comment_placement)).parse(input)

    # Then: Verify parser extracts correct description based on comment placement
    assert result == return_value


@pytest.mark.no_db
def test_parse_comments_in_functions() -> None:
    """Verify that file_parser correctly extracts function descriptions from different comment styles and placements."""
    # Given: Shell functions with various comment styles and placements
    text = dedent("""
        no_comment() {echo "Hello World"; }

        match_top_comment() {
            # This is a top comment
            echo "Hello World" # This is a comment
            echo "something else"
            # end function
        }

        no_matching_comments() {
            echo "Hello World";
            # Comment
            echo "something else" # comment
        }

        structured_comment() {

            # DESC:   This is a structured comment with a description
            # ARGS:   None
            # USAGE:  structured_comment [options]
            echo "Hello World"; # comment
            # comment
            echo "something else"
        }

        """)

    # When: Parse the text containing multiple function definitions
    result = file_parser(CommentPlacement.BEST).parse(text).commands

    # Then: Verify each function is parsed with correct description based on comment style
    # Function with no comments should have no description
    assert result[0] == ParsedCommand(
        code='echo "Hello World";',
        command_type=CommandType.FUNCTION,
        description=None,
        name="no_comment",
    )

    # Function with top comment should use it as description
    assert result[1] == ParsedCommand(
        name="match_top_comment",
        code='\n    # This is a top comment\n    echo "Hello World" # This is a comment\n    echo "something else"\n    # end function',
        description="This is a top comment",
        command_type=CommandType.FUNCTION,
    )

    # Function with only inline/end comments should have no description
    assert result[2] == ParsedCommand(
        name="no_matching_comments",
        code='\n    echo "Hello World";\n    # Comment\n    echo "something else" # comment',
        description=None,
        command_type=CommandType.FUNCTION,
    )

    # Function with structured comment block should use DESC field as description
    assert result[3] == ParsedCommand(
        name="structured_comment",
        code='\n\n    # DESC:   This is a structured comment with a description\n    # ARGS:   None\n    # USAGE:  structured_comment [options]\n    echo "Hello World"; # comment\n    # comment\n    echo "something else"',
        description="This is a structured comment with a description",
        command_type=CommandType.FUNCTION,
    )


@pytest.mark.no_db
def test_parse_file() -> None:
    """Verify that file_parser correctly extracts and categorizes shell commands with their descriptions."""
    # When: Parse a shell script containing mixed command types and comment styles
    result = list(file_parser(CommentPlacement.BEST).parse(SAMPLE_FILE).commands)

    # Then: Verify commands are correctly categorized by type
    aliases = [i for i in result if i.command_type == CommandType.ALIAS]
    exports = [i for i in result if i.command_type == CommandType.EXPORT]
    functions = [i for i in result if i.command_type == CommandType.FUNCTION]

    # Verify expected number of each command type was found
    assert len(aliases) == 3
    assert len(exports) == 3
    assert len(functions) == 3

    # Verify each command was parsed with correct metadata and description based on comment placement
    assert result == [
        ParsedCommand(
            name="PATH",
            code="one",
            description="comment above",
            command_type=CommandType.EXPORT,
        ),
        ParsedCommand(
            name="one",
            code="one",
            description="comment above",
            command_type=CommandType.ALIAS,
        ),
        ParsedCommand(
            name="one",
            code='\n    # comment inline\n    builtin cd "$@" || return 1\n    ll',
            description="comment inline",
            command_type=CommandType.FUNCTION,
        ),
        ParsedCommand(
            name="TEXT",
            code="two",
            description="comment inline",
            command_type=CommandType.EXPORT,
        ),
        ParsedCommand(
            name="two",
            code='\n        echo "Hello World";\n   ',
            description="comment above",
            command_type=CommandType.FUNCTION,
        ),
        ParsedCommand(
            name="ls",
            code="two",
            description="comment inline [arg]",
            command_type=CommandType.ALIAS,
        ),
        ParsedCommand(
            name="three",
            code='echo "Hello World";',
            description=None,
            command_type=CommandType.FUNCTION,
        ),
        ParsedCommand(
            name="ls",
            code="three",
            description=None,
            command_type=CommandType.ALIAS,
        ),
        ParsedCommand(
            name="PATH",
            code="$PATH:/usr/local/bin",
            description=None,
            command_type=CommandType.EXPORT,
        ),
    ]
