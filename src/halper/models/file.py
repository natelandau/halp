"""Representation of a file."""

from peewee import TextField

from .connection import BaseModel


class File(BaseModel):
    """Files model."""

    name = TextField()
    path = TextField()

    def __str__(self) -> str:  # pragma: no cover
        """Return string representation of file."""
        return f"{self.__data__}"


class TempFile(BaseModel):
    """Temporary files model."""

    name = TextField()
    path = TextField()
