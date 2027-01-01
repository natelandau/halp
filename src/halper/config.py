"""Load and validate settings from config files and environment variables."""

from __future__ import annotations

import difflib
import os
import re
import tomllib
from collections import ChainMap
from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from halper import constants
from halper.constants import CommentPlacement

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence


class ConfigError(Exception):
    """Report every invalid setting found while loading the configuration.

    Attributes:
        errors: One line per invalid setting, naming the setting, source, bad value, and what is allowed.
    """

    def __init__(self, errors: Sequence[str]) -> None:
        """Store each error line and join them for the exception message."""
        self.errors: tuple[str, ...] = tuple(errors)
        super().__init__("\n".join(self.errors))


@dataclass(frozen=True)
class CategoryConfig:
    """Hold one category that the user defined, with the regexes that match commands to it."""

    name: str
    description: str = ""
    code_regex: str = ""
    comment_regex: str = ""
    command_name_regex: str = ""
    path_regex: str = ""


@dataclass(frozen=True)
class Config:
    """Hold the resolved, validated settings for one run of the CLI."""

    file_globs: tuple[str, ...]
    file_exclude_regex: str
    command_name_ignore_regex: str
    comment_placement: CommentPlacement
    categories: tuple[CategoryConfig, ...]
    db_path: Path


@dataclass(frozen=True)
class LoadedConfig:
    """Pair the loaded settings with warnings the CLI prints before the run."""

    config: Config
    warnings: tuple[str, ...]


_ENV_PREFIX = "HALP_"
# Low enough to catch a typo, high enough to ignore settings that other halp versions used
_MISSPELLING_SIMILARITY = 0.8


@dataclass(frozen=True)
class _SourcedValue:
    """Pair a raw setting value with where it came from, for error messages."""

    value: object
    source: str


@dataclass(frozen=True)
class _Problem:
    """Describe a value that cannot be used. `subkey` locates it inside a table, as in `.git.name`."""

    value: object
    expected: str
    subkey: str = ""


class _InvalidValueError(Exception):
    """Signal that a raw value cannot convert, carrying every problem found in it."""

    def __init__(self, *problems: _Problem) -> None:
        self.problems = problems
        super().__init__(", ".join(problem.expected for problem in problems))


def _to_str(value: object) -> str:
    if isinstance(value, str):
        return value
    raise _InvalidValueError(_Problem(value=value, expected="a string"))


def _to_name(value: object) -> str:
    if isinstance(value, str) and value.strip():
        return value
    raise _InvalidValueError(_Problem(value=value, expected="a name that is not empty"))


def find_regex_error(text: str) -> str | None:
    """Check a regex before it is saved or used, so a bad one is reported where it was written.

    Args:
        text: The regex to check.

    Returns:
        str | None: Why the regex cannot compile, or None if it can.
    """
    try:
        re.compile(pattern=text, flags=re.IGNORECASE)
    # A repetition count that is too large raises OverflowError
    except (re.error, OverflowError) as e:
        return str(e)
    return None


def _to_regex(value: object) -> str:
    text = _to_str(value)
    if error := find_regex_error(text):
        raise _InvalidValueError(_Problem(value=value, expected=f"a valid regex ({error})"))
    return text


def _to_comment_placement(value: object) -> CommentPlacement:
    try:
        return CommentPlacement(_to_str(value).strip().lower())
    except (ValueError, _InvalidValueError) as e:
        expected = f"one of {', '.join(CommentPlacement)}"
        raise _InvalidValueError(_Problem(value=value, expected=expected)) from e


def _to_path(value: object) -> Path:
    text = _to_str(value)
    if not text:
        raise _InvalidValueError(_Problem(value=value, expected="a path that is not empty"))
    try:
        return Path(text).expanduser().absolute()
    except RuntimeError as e:
        expected = "a path that starts with the home folder of a user that exists"
        raise _InvalidValueError(_Problem(value=value, expected=expected)) from e


def _to_globs(value: object) -> tuple[str, ...]:
    if isinstance(value, list):
        globs = tuple(item for item in value if isinstance(item, str) and item.strip())
        if len(globs) == len(value):
            return globs
    expected = 'a list of paths or globs, such as ["~/.bashrc"]'
    raise _InvalidValueError(_Problem(value=value, expected=expected))


_CATEGORY_CONVERTERS: dict[str, Callable[[object], str]] = {
    "name": _to_name,
    "description": _to_str,
    "code_regex": _to_regex,
    "comment_regex": _to_regex,
    "command_name_regex": _to_regex,
    "path_regex": _to_regex,
}


def _to_category(value: object) -> CategoryConfig:
    if not isinstance(value, dict):
        raise _InvalidValueError(_Problem(value=value, expected="a table of settings"))

    converted: dict[str, str] = {}
    problems: list[_Problem] = []
    # Start with no name, so a category without one fails the same check as an empty name
    for key, item in {"name": None, **{key.lower(): item for key, item in value.items()}}.items():
        converter = _CATEGORY_CONVERTERS.get(key)
        if converter is None:
            expected = f"one of the settings {', '.join(_CATEGORY_CONVERTERS)}"
            problems.append(_Problem(value=item, expected=expected, subkey=f".{key}"))
            continue
        try:
            converted[key] = converter(item)
        except _InvalidValueError as e:
            problems.extend(replace(problem, subkey=f".{key}") for problem in e.problems)
    if problems:
        raise _InvalidValueError(*problems)
    return CategoryConfig(**converted)


def _to_categories(value: object) -> tuple[CategoryConfig, ...]:
    if not isinstance(value, dict):
        raise _InvalidValueError(_Problem(value=value, expected="a table of categories"))

    categories: dict[str, CategoryConfig] = {}
    problems: list[_Problem] = []
    for key, table in value.items():
        try:
            category = _to_category(table)
        except _InvalidValueError as e:
            problems.extend(
                replace(problem, subkey=f".{key}{problem.subkey}") for problem in e.problems
            )
            continue
        if category.name in categories:
            expected = "a name that no other category has"
            problems.append(_Problem(value=category.name, expected=expected, subkey=f".{key}.name"))
        categories[category.name] = category
    if problems:
        raise _InvalidValueError(*problems)
    return tuple(categories.values())


_CONVERTERS: dict[str, Callable[[object], object]] = {
    "file_globs": _to_globs,
    "file_exclude_regex": _to_regex,
    "command_name_ignore_regex": _to_regex,
    "comment_placement": _to_comment_placement,
    "categories": _to_categories,
    "db_path": _to_path,
}


def _parse_toml_value(text: str) -> object:
    try:
        return tomllib.loads(f"v = {text}")["v"]
    except tomllib.TOMLDecodeError as e:
        raise _InvalidValueError(_Problem(value=text, expected=f"a TOML value ({e})")) from e


def _parse_globs_text(text: str) -> object:
    if text.lstrip().startswith("["):
        return _parse_toml_value(text)
    return [item.strip() for item in text.split(",")]


# Settings that are not strings need parsing, because an environment variable holds only text
_ENVIRONMENT_PARSERS: dict[str, Callable[[str], object]] = {
    "file_globs": _parse_globs_text,
    "categories": _parse_toml_value,
}


def _describe_problems(error: _InvalidValueError, *, key: str, source: str) -> list[str]:
    return [
        f"`{key}{problem.subkey}` from {source}: {problem.value!r} is invalid; "
        f"expected {problem.expected}"
        for problem in error.problems
    ]


def _read_toml(path: Path, errors: list[str]) -> dict[str, Any]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        errors.append(f"{path}: invalid TOML ({e})")
    except UnicodeDecodeError as e:
        errors.append(f"{path}: cannot read file; expected UTF-8 text ({e})")
    except OSError as e:
        errors.append(f"{path}: cannot read file ({e})")
    return {}


def _read_config_files(
    paths: Sequence[Path], errors: list[str], warnings: list[str]
) -> dict[str, _SourcedValue]:
    layer: dict[str, _SourcedValue] = {}
    for path in paths:
        if not path.exists():
            continue
        for raw_key, value in _read_toml(path=path, errors=errors).items():
            key = raw_key.lower()
            if key in _CONVERTERS:
                layer[key] = _SourcedValue(value=value, source=str(path))
            elif matches := difflib.get_close_matches(
                word=key, possibilities=_CONVERTERS, n=1, cutoff=_MISSPELLING_SIMILARITY
            ):
                warnings.append(
                    f"Unknown setting `{raw_key}` in {path}; did you mean `{matches[0]}`?"
                )
    return layer


def _read_environment(environ: Mapping[str, str], errors: list[str]) -> dict[str, _SourcedValue]:
    layer: dict[str, _SourcedValue] = {}
    for key in _CONVERTERS:
        variable = f"{_ENV_PREFIX}{key.upper()}"
        text = environ.get(variable)
        # An empty variable counts as unset, so a blanked export cannot break every run
        if not text:
            continue
        source = f"environment variable {variable}"
        parser = _ENVIRONMENT_PARSERS.get(key)
        try:
            layer[key] = _SourcedValue(value=parser(text) if parser else text, source=source)
        except _InvalidValueError as e:
            errors.extend(_describe_problems(error=e, key=key, source=source))
    return layer


def _convert_all(values: Mapping[str, _SourcedValue], errors: list[str]) -> dict[str, Any]:
    converted: dict[str, Any] = {}
    for key, sourced in values.items():
        try:
            converted[key] = _CONVERTERS[key](sourced.value)
        except _InvalidValueError as e:
            errors.extend(_describe_problems(error=e, key=key, source=sourced.source))
    return converted


def load_config(
    *, config_paths: Sequence[Path] | None = None, environ: Mapping[str, str] | None = None
) -> LoadedConfig:
    """Build the validated settings for a run from config files and the environment.

    Each layer overrides the ones before it: the config files in order, then `HALP_*`
    environment variables.

    Args:
        config_paths: Config files in precedence order. Missing files are skipped. Defaults to
            the package default, user, and development config files.
        environ: Environment variables to read. Defaults to `os.environ`.

    Returns:
        LoadedConfig: The resolved settings and any warnings about the config files.

    Raises:
        ConfigError: If a file cannot be read or any value is invalid, listing every problem.
    """
    if config_paths is None:
        config_paths = (
            constants.DEFAULT_CONFIG_PATH,
            constants.USER_CONFIG_PATH,
            constants.DEV_CONFIG_PATH,
        )
    environ = os.environ if environ is None else environ

    errors: list[str] = []
    warnings: list[str] = []
    file_layer = _read_config_files(paths=config_paths, errors=errors, warnings=warnings)
    default_layer = {"db_path": _SourcedValue(value=str(constants.DB_PATH), source="default")}
    values = ChainMap(_read_environment(environ=environ, errors=errors), file_layer, default_layer)
    converted = _convert_all(values=values, errors=errors)
    if not errors:
        errors.extend(
            f"`{field.name}` has no value; expected it in {constants.DEFAULT_CONFIG_PATH}"
            for field in fields(Config)
            if field.name not in converted
        )
    if errors:
        raise ConfigError(errors)
    return LoadedConfig(config=Config(**converted), warnings=tuple(warnings))
