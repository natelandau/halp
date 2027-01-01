"""Test that the test run cannot reach the files of the person who runs it."""

import tempfile
from pathlib import Path

import pytest

from halper import constants


@pytest.mark.no_db
@pytest.mark.parametrize(
    "path",
    [
        Path.home(),
        constants.USER_CONFIG_PATH,
        constants.DB_PATH,
        constants.STATE_DIR,
        constants.CACHE_DIR,
    ],
)
def test_user_paths_are_in_a_temporary_folder(path) -> None:
    """Verify user paths are temporary even in a test that patches nothing."""
    assert path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
