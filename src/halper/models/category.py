"""Representations of a category."""

from peewee import (
    AutoField,
    BooleanField,
    DeferredForeignKey,
    ForeignKeyField,
    TextField,
)

from .connection import BaseModel


class Category(BaseModel):
    """Categories model."""

    id = AutoField()  # Explicit PK so type checkers see Peewee's auto-created primary key
    name = TextField(unique=True)
    description = TextField(null=True)
    code_regex = TextField(null=True)
    comment_regex = TextField(null=True)
    command_name_regex = TextField(null=True)
    path_regex = TextField(null=True)

    def __str__(self) -> str:  # pragma: no cover
        """Return string representation of category."""
        return f"{self.__data__}"


class CommandCategory(BaseModel):
    """Command categories model."""

    command = DeferredForeignKey(rel_model_name="Command", backref="categories")
    category = ForeignKeyField(model=Category, backref="commands")
    is_custom = BooleanField(default=False)

    def __str__(self) -> str:  # pragma: no cover
        """Return string representation of command category."""
        return f"{self.__data__}"
