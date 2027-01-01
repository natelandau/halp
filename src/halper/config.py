"""Load and validate settings from config files and environment variables."""

from __future__ import annotations

import difflib
import os
import re
import tomllib
from collections import ChainMap
from dataclasses import dataclass, fields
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
class _CategoryProblem:
    """Describe one mistake inside the categories table."""

    key: str
    value: object
    expected: str


class _InvalidValueError(Exception):
    """Signal that a raw value cannot convert, carrying what was expected."""

    def __init__(self, expected: str) -> None:
        self.expected = expected
        super().__init__(expected)


class _InvalidCategoriesError(Exception):
    """Signal that the categories table has mistakes, carrying all of them."""

    def __init__(self, problems: Sequence[_CategoryProblem]) -> None:
        self.problems = tuple(problems)
        super().__init__(", ".join(problem.key for problem in problems))


def _to_str(value: object) -> str:
    if isinstance(value, str):
        return value
    msg = "a string"
    raise _InvalidValueError(msg)


def _to_name(value: object) -> str:
    if isinstance(value, str) and value.strip():
        return value
    msg = "a name that is not empty"
    raise _InvalidValueError(msg)


def _to_regex(value: object) -> str:
    text = _to_str(value)
    try:
        re.compile(text, flags=re.IGNORECASE)
    except re.error as e:
        msg = f"a valid regex ({e})"
        raise _InvalidValueError(msg) from e
    return text


def _to_comment_placement(value: object) -> CommentPlacement:
    try:
        return CommentPlacement(_to_str(value).strip().lower())
    except (ValueError, _InvalidValueError) as e:
        msg = f"one of {', '.join(CommentPlacement)}"
        raise _InvalidValueError(msg) from e


def _to_path(value: object) -> Path:
    text = _to_str(value)
    if not text:
        msg = "a path that is not empty"
        raise _InvalidValueError(msg)
    return Path(text).expanduser().absolute()


def _parse_toml_value(text: str, *, expected: str) -> object:
    try:
        return tomllib.loads(f"v = {text}")["v"]
    except tomllib.TOMLDecodeError as e:
        msg = f"{expected} ({e})"
        raise _InvalidValueError(msg) from e


def _to_globs(value: object) -> tuple[str, ...]:
    expected = 'a list of paths or globs, such as ["~/.bashrc"]'
    if not isinstance(value, list):
        raise _InvalidValueError(expected)
    globs = [item for item in value if isinstance(item, str) and item.strip()]
    if len(globs) != len(value):
        raise _InvalidValueError(expected)
    return tuple(globs)


_CATEGORY_CONVERTERS: dict[str, Callable[[object], str]] = {
    "name": _to_name,
    "description": _to_str,
    "code_regex": _to_regex,
    "comment_regex": _to_regex,
    "command_name_regex": _to_regex,
    "path_regex": _to_regex,
}


def _convert_category(
    category_key: str, table: Mapping[str, object], problems: list[_CategoryProblem]
) -> CategoryConfig | None:
    converted: dict[str, str] = {}
    problem_count = len(problems)
    values = {"name": None, **{key.lower(): value for key, value in table.items()}}
    for key, value in values.items():
        converter = _CATEGORY_CONVERTERS.get(key)
        if converter is None:
            expected = f"one of the settings {', '.join(_CATEGORY_CONVERTERS)}"
            problems.append(
                _CategoryProblem(key=f"{category_key}.{key}", value=value, expected=expected)
            )
            continue
        try:
            converted[key] = converter(value)
        except _InvalidValueError as e:
            problems.append(
                _CategoryProblem(key=f"{category_key}.{key}", value=value, expected=e.expected)
            )
    return CategoryConfig(**converted) if len(problems) == problem_count else None


def _to_categories(value: object) -> tuple[CategoryConfig, ...]:
    if not isinstance(value, dict):
        msg = "a table of categories"
        raise _InvalidValueError(msg)

    categories: dict[str, CategoryConfig] = {}
    problems: list[_CategoryProblem] = []
    for raw_key, table in value.items():
        category_key = f"categories.{raw_key}"
        if not isinstance(table, dict):
            problems.append(
                _CategoryProblem(key=category_key, value=table, expected="a table of settings")
            )
            continue
        category = _convert_category(category_key=category_key, table=table, problems=problems)
        if category is None:
            continue
        if category.name in categories:
            problems.append(
                _CategoryProblem(
                    key=f"{category_key}.name",
                    value=category.name,
                    expected="a name that no other category has",
                )
            )
            continue
        categories[category.name] = category

    if problems:
        raise _InvalidCategoriesError(problems)
    return tuple(categories.values())


_CONVERTERS: dict[str, Callable[[object], object]] = {
    "file_globs": _to_globs,
    "file_exclude_regex": _to_regex,
    "command_name_ignore_regex": _to_regex,
    "comment_placement": _to_comment_placement,
    "categories": _to_categories,
    "db_path": _to_path,
}


def _split_globs_text(text: str) -> object:
    if text.lstrip().startswith("["):
        return _parse_toml_value(text, expected="a TOML array of strings")
    return [item.strip() for item in text.split(",")]


def _parse_categories_text(text: str) -> object:
    return _parse_toml_value(text, expected="a TOML inline table")


# Settings that are not strings need parsing, because an environment variable holds only text
_ENVIRONMENT_PARSERS: dict[str, Callable[[str], object]] = {
    "file_globs": _split_globs_text,
    "categories": _parse_categories_text,
}


def _describe_invalid(key: str, *, sourced: _SourcedValue, expected: str) -> str:
    return f"`{key}` from {sourced.source}: {sourced.value!r} is invalid; expected {expected}"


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
                key, _CONVERTERS, n=1, cutoff=_MISSPELLING_SIMILARITY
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
        sourced = _SourcedValue(value=text, source=f"environment variable {variable}")
        if parser := _ENVIRONMENT_PARSERS.get(key):
            try:
                sourced = _SourcedValue(value=parser(text), source=sourced.source)
            except _InvalidValueError as e:
                errors.append(_describe_invalid(key, sourced=sourced, expected=e.expected))
                continue
        layer[key] = sourced
    return layer


def _convert_all(values: Mapping[str, _SourcedValue], errors: list[str]) -> dict[str, Any]:
    converted: dict[str, Any] = {}
    for key, sourced in values.items():
        try:
            converted[key] = _CONVERTERS[key](sourced.value)
        except _InvalidValueError as e:
            errors.append(_describe_invalid(key, sourced=sourced, expected=e.expected))
        except _InvalidCategoriesError as e:
            errors.extend(
                _describe_invalid(
                    problem.key,
                    sourced=_SourcedValue(value=problem.value, source=sourced.source),
                    expected=problem.expected,
                )
                for problem in e.problems
            )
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
    values = ChainMap(_read_environment(environ, errors=errors), file_layer, default_layer)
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
