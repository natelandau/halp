"""Representation of a command."""

from peewee import AutoField, BooleanField, ForeignKeyField, TextField

from .category import Category, CommandCategory
from .connection import BaseModel
from .file import File


class Command(BaseModel):
    """Commands model."""

    id = AutoField()  # Explicit PK so type checkers see Peewee's auto-created primary key
    code = TextField()
    command_type = TextField()  # CommandType enum value
    description = TextField(null=True)
    file = ForeignKeyField(model=File, backref="commands", null=True)
    name = TextField(index=True)
    hidden = BooleanField(default=False)
    has_custom_description = BooleanField(default=False)

    def __str__(self) -> str:  # pragma: no cover
        """Return string representation of command."""
        return f"{self.__data__}"

    @property
    def escaped_desc(self) -> str:
        """Return escaped description."""
        return self.description.replace("[", "\\[") if self.description else ""

    @property
    def category_names(self) -> list[str]:
        """Return a list of category names associated with this command.

        Retrieve the names of categories linked to the current command instance from the database, ordered alphabetically by category name.

        Returns:
            list[str]: A list of category names.
        """
        # Retrieve category names associated with this command
        category_query = (
            Category.select(Category.name)
            .join(CommandCategory)
            .join(Command)
            .where(Command.id == self.id)
            .order_by(Category.name)
        )

        # Construct the list of category names
        return [category.name for category in category_query]
