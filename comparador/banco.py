"""Conexão com o PostgreSQL."""

import os

from sqlalchemy import Engine, create_engine


def criar_engine() -> Engine:
    """Cria a conexão a partir da variável de ambiente DATABASE_URL.

    pool_pre_ping testa a conexão antes de usá-la: o Neon encerra as conexões
    quando o banco dorme.
    """
    return create_engine(
        os.environ["DATABASE_URL"],
        pool_pre_ping=True,
        connect_args={"connect_timeout": 15},
    )
