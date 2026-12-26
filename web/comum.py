"""O que as telas do site compartilham: páginas e acesso ao banco."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from fastapi.templating import Jinja2Templates
from sqlalchemy import Engine
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session

from comparador.banco import BancoIndisponivel, criar_engine, traduzir_erros
from comparador.formato import diferenca, dinheiro

PASTA = Path(__file__).parent
templates = Jinja2Templates(directory=PASTA / "templates")
templates.env.filters |= {"dinheiro": dinheiro, "diferenca": diferenca}

# Uma engine por processo, criada só no primeiro uso.
engine_compartilhada = lru_cache(maxsize=1)(criar_engine)


@contextmanager
def usar_banco() -> Iterator[Engine]:
    """Entrega a engine; qualquer falha vira BancoIndisponivel."""
    if not os.environ.get("DATABASE_URL"):
        raise BancoIndisponivel(
            "Banco não configurado: cadastre DATABASE_URL no Vercel."
        )
    try:
        engine = engine_compartilhada()
    except ArgumentError:
        raise BancoIndisponivel("DATABASE_URL está em um formato inválido.") from None
    with traduzir_erros():
        yield engine


@contextmanager
def abrir_sessao() -> Iterator[Session]:
    with usar_banco() as engine, Session(engine) as sessao:
        yield sessao
