"""The database connection that every model shares."""

from peewee import DatabaseProxy

# The database path comes from the settings, which load after the models are defined
database_proxy = DatabaseProxy()
