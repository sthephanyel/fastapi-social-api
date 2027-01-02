import unittest

from tests.base import engine  # noqa: I001  (configura o banco de teste)

from alembic import command
from alembic.config import Config
from sqlmodel import SQLModel


class MigrationsTest(unittest.TestCase):
    def setUp(self):
        self.config = Config("alembic.ini")
        SQLModel.metadata.drop_all(engine)
        command.stamp(self.config, "base", purge=True)

    def test_migrations_build_the_models_and_can_be_undone(self):
        command.upgrade(self.config, "head")
        # Levanta erro se algum model mudou sem migração.
        command.check(self.config)
        command.downgrade(self.config, "base")
        command.upgrade(self.config, "head")
