"""Conexão com o PostgreSQL."""

import os

from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.exc import OperationalError, ProgrammingError

from comparador.modelos import VERSAO_DO_BANCO, Nota


class BancoIndisponivel(Exception):
    """O app não pode usar o banco. A mensagem pode ser mostrada ao usuário."""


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


def conferir_banco(engine: Engine) -> int:
    """Confere a conexão e a versão do banco e devolve o total de notas."""
    # "from None" descarta o erro original, que pode revelar o servidor.
    try:
        with engine.connect() as conexao:
            versao = conexao.scalar(text("SELECT version_num FROM alembic_version"))
            if versao != VERSAO_DO_BANCO:
                raise BancoIndisponivel(
                    "Banco desatualizado: rode o workflow Migrar banco no GitHub."
                )
            return conexao.scalar(select(func.count(Nota.id)))
    except OperationalError:
        raise BancoIndisponivel(
            "Não foi possível conectar ao banco. Confira DATABASE_URL."
        ) from None
    except ProgrammingError:
        raise BancoIndisponivel(
            "As tabelas não existem: rode o workflow Migrar banco no GitHub."
        ) from None
