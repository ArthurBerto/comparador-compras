"""Conexão com o PostgreSQL."""

import os
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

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


@contextmanager
def traduzir_erros() -> Iterator[None]:
    """Troca os erros do banco por mensagens que podem ir para a tela."""
    # "from None" descarta o erro original, que pode revelar o servidor.
    try:
        yield
    except OperationalError:
        raise BancoIndisponivel(
            "Não foi possível conectar ao banco. Confira DATABASE_URL."
        ) from None
    except ProgrammingError:
        raise BancoIndisponivel(
            "Tabelas ausentes ou desatualizadas: rode o workflow Migrar banco no "
            "GitHub."
        ) from None
    except IntegrityError:
        # O site confere os dados antes de salvar. Uma recusa aqui costuma ser uma
        # regra antiga do banco, que a migração pendente mudaria.
        raise BancoIndisponivel(
            "O banco recusou os dados, e nada foi salvo. Se o site foi atualizado há "
            "pouco, rode o workflow Migrar banco no GitHub."
        ) from None


def conferir_banco(engine: Engine) -> int:
    """Confere a conexão e a versão do banco e devolve o total de notas."""
    with traduzir_erros(), engine.connect() as conexao:
        versao = conexao.scalar(text("SELECT version_num FROM alembic_version"))
        if versao != VERSAO_DO_BANCO:
            raise BancoIndisponivel(
                "Banco desatualizado: rode o workflow Migrar banco no GitHub."
            )
        return conexao.scalar(select(func.count(Nota.id)))
