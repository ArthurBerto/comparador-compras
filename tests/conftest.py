import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.orm import Session

from comparador.banco import criar_engine


@pytest.fixture(scope="session")
def alembic_config():
    """Aponta o app para o banco de testes, que é APAGADO a cada execução.

    Usa TEST_DATABASE_URL, e não DATABASE_URL, para nunca atingir o banco real.
    """
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
        yield Config("alembic.ini")


@pytest.fixture
def engine(alembic_config):
    engine = criar_engine()
    with engine.begin() as conexao:
        conexao.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(alembic_config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def sessao(engine):
    with Session(engine) as sessao:
        yield sessao
