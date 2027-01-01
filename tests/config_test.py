"""Test loading settings from config files and environment variables."""

from collections.abc import Mapping
from pathlib import Path

import pytest

from halper import constants
from halper.config import CategoryConfig, ConfigError, LoadedConfig, load_config
from halper.constants import CommentPlacement

pytestmark = pytest.mark.no_db


def load(
    tmp_path: Path, *, toml: str = "", environ: Mapping[str, str] | None = None
) -> LoadedConfig:
    """Load the package defaults, then a user config file holding `toml`."""
    user_config_path = tmp_path / "user.toml"
    user_config_path.write_text(toml)
    return load_config(
        config_paths=[constants.DEFAULT_CONFIG_PATH, user_config_path], environ=environ or {}
    )


@pytest.mark.parametrize(
    ("environ", "expected"),
    [({}, ("/dev",)), ({"HALP_FILE_GLOBS": "/env"}, ("/env",))],
)
def test_load_config_precedence(tmp_path, environ, expected) -> None:
    """Verify a later file beats an earlier one, and the environment beats every file."""
    config_paths = [constants.DEFAULT_CONFIG_PATH]
    for name in ("user", "dev"):
        config_paths.append(tmp_path / f"{name}.toml")
        config_paths[-1].write_text(f'file_globs = ["/{name}"]')

    loaded = load_config(config_paths=config_paths, environ=environ)

    assert loaded.config.file_globs == expected


@pytest.mark.parametrize(
    ("toml", "environ", "key", "expected"),
    [
        ('FILE_GLOBS = ["/a"]', {}, "file_globs", ("/a",)),
        ("file_globs = []", {}, "file_globs", ()),
        ("", {"HALP_FILE_GLOBS": '["/a", "/b"]'}, "file_globs", ("/a", "/b")),
        ("", {"HALP_FILE_GLOBS": "/a, /b"}, "file_globs", ("/a", "/b")),
        ('file_globs = ["/a"]', {"HALP_FILE_GLOBS": ""}, "file_globs", ("/a",)),
        ('comment_placement = "ABOVE"', {}, "comment_placement", CommentPlacement.ABOVE),
        ('db_path = "~/h.sqlite"', {}, "db_path", Path.home() / "h.sqlite"),
        ('db_path = "h.sqlite"', {}, "db_path", Path.cwd() / "h.sqlite"),
        ("", {}, "db_path", constants.DB_PATH),
        (
            '[categories.git]\nNAME = "git"\ncode_regex = "^git"',
            {},
            "categories",
            (CategoryConfig(name="git", code_regex="^git"),),
        ),
        (
            "",
            {"HALP_CATEGORIES": '{git = {name = "git"}}'},
            "categories",
            (CategoryConfig(name="git"),),
        ),
    ],
)
def test_load_config_values(tmp_path, toml, environ, key, expected) -> None:
    """Verify each setting converts from the forms a file or the environment can hold."""
    loaded = load(tmp_path, toml=toml, environ=environ)

    assert getattr(loaded.config, key) == expected


@pytest.mark.parametrize(
    ("toml", "environ", "fragments"),
    [
        ('file_globs = "/x/*"', {}, ["`file_globs`", "user.toml", "'/x/*'"]),
        ("file_globs = [1]", {}, ["`file_globs`"]),
        ('file_exclude_regex = "["', {}, ["`file_exclude_regex`", "'['"]),
        ('file_exclude_regex = "a{99999999999999}"', {}, ["`file_exclude_regex`"]),
        ("command_name_ignore_regex = 1", {}, ["`command_name_ignore_regex`"]),
        ('db_path = ""', {}, ["`db_path`"]),
        ('db_path = "~no_such_user/h.sqlite"', {}, ["`db_path`", "'~no_such_user/h.sqlite'"]),
        (
            "",
            {"HALP_COMMENT_PLACEMENT": "sideways"},
            ["`comment_placement`", "HALP_COMMENT_PLACEMENT", "'sideways'", "best"],
        ),
        ("categories = 1", {}, ["`categories`"]),
        ("categories.a = 1", {}, ["`categories.a`"]),
        ('[categories.a]\ncode_regex = "x"', {}, ["`categories.a.name`"]),
        ('[categories.a]\nname = ""', {}, ["`categories.a.name`"]),
        ('[categories.a]\nname = "a"\npath_regex = "["', {}, ["`categories.a.path_regex`", "'['"]),
        ('[categories.a]\nname = "a"\nregex = "x"', {}, ["`categories.a.regex`"]),
        (
            '[categories.a]\nname = "x"\n[categories.b]\nname = "x"',
            {},
            ["`categories.b.name`", "'x'"],
        ),
        ("file_globs = [", {}, ["user.toml", "TOML"]),
        ("", {"HALP_CATEGORIES": "{"}, ["`categories`", "HALP_CATEGORIES"]),
    ],
)
def test_load_config_rejects_invalid_values(tmp_path, toml, environ, fragments) -> None:
    """Verify an invalid value gives one error that names the setting and its source."""
    with pytest.raises(ConfigError) as exc_info:
        load(tmp_path, toml=toml, environ=environ)

    (error,) = exc_info.value.errors
    for fragment in fragments:
        assert fragment in error


def test_load_config_rejects_file_that_is_not_utf8(tmp_path) -> None:
    """Verify a config file that is not text gives an error that names the file."""
    config_path = tmp_path / "binary.toml"
    config_path.write_bytes(b"\xff")

    with pytest.raises(ConfigError, match=r"binary\.toml"):
        load_config(config_paths=[constants.DEFAULT_CONFIG_PATH, config_path], environ={})


def test_load_config_reports_every_error(tmp_path) -> None:
    """Verify one run reports all invalid settings, not only the first."""
    toml = 'file_exclude_regex = "["\n[categories.a]\nname = ""\ncode_regex = "["'

    with pytest.raises(ConfigError) as exc_info:
        load(tmp_path, toml=toml)

    assert len(exc_info.value.errors) == 3


@pytest.mark.parametrize(
    ("key", "suggestion"),
    [
        ("comment_placements", "comment_placement"),
        ("file_glob", "file_globs"),
        ("uncategorized_name", None),
        ("case_sensitive", None),
    ],
)
def test_load_config_warns_about_misspelled_settings(tmp_path, key, suggestion) -> None:
    """Verify an unknown setting gives a warning only when it resembles a real one."""
    warnings = load(tmp_path, toml=f'{key} = "x"').warnings

    if suggestion is None:
        assert warnings == ()
    else:
        (warning,) = warnings
        for fragment in (key, suggestion, "user.toml"):
            assert fragment in warning
