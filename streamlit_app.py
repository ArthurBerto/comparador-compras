"""Ponto de entrada do app."""

import os

import streamlit as st
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError, ProgrammingError

from comparador import tela_importar
from comparador.banco import criar_engine
from comparador.modelos import Nota

engine_compartilhada = st.cache_resource(criar_engine)


def banco_pronto() -> bool:
    """Mostra a situação do banco e diz se o app pode usá-lo."""
    # As mensagens não incluem o erro original, que pode revelar o servidor.
    if not os.environ.get("DATABASE_URL"):
        st.warning("Banco não configurado: cadastre DATABASE_URL em Secrets.")
        return False
    try:
        with engine_compartilhada().connect() as conexao:
            total = conexao.scalar(select(func.count(Nota.id)))
    except OperationalError:
        st.error("Não foi possível conectar ao banco. Confira DATABASE_URL.")
    except ProgrammingError:
        st.error("As tabelas não existem: rode o workflow Migrar banco no GitHub.")
    else:
        st.caption(f"Banco conectado. Notas salvas: {total}")
        return True
    return False


st.set_page_config(page_title="Comparador de compras", page_icon="🛒")

st.title("Comparador de compras")
if banco_pronto():
    tela_importar.mostrar(engine_compartilhada())
