"""The database connection that every model shares."""

from peewee import DatabaseProxy, Model

# The database path comes from the settings, which load after the models are defined
database_proxy = DatabaseProxy()


class BaseModel(Model):
    """Connect a model to the shared database."""

    class Meta:
        """Meta class for base model."""

        database = database_proxy
