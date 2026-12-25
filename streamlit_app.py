"""Ponto de entrada do app."""

import os

import streamlit as st
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError, ProgrammingError

from comparador import tela_comparar, tela_importar, tela_notas, tela_produtos
from comparador.banco import criar_engine
from comparador.modelos import VERSAO_DO_BANCO, Nota

engine_compartilhada = st.cache_resource(criar_engine)


def banco_pronto() -> bool:
    """Mostra a situação do banco e diz se o app pode usá-lo."""
    # As mensagens não incluem o erro original, que pode revelar o servidor.
    if not os.environ.get("DATABASE_URL"):
        st.warning("Banco não configurado: cadastre DATABASE_URL em Secrets.")
        return False
    try:
        with engine_compartilhada().connect() as conexao:
            versao = conexao.scalar(text("SELECT version_num FROM alembic_version"))
            if versao != VERSAO_DO_BANCO:
                st.error("Banco desatualizado: rode o workflow Migrar banco no GitHub.")
                return False
            total = conexao.scalar(select(func.count(Nota.id)))
    except OperationalError:
        st.error("Não foi possível conectar ao banco. Confira DATABASE_URL.")
    except ProgrammingError:
        st.error("As tabelas não existem: rode o workflow Migrar banco no GitHub.")
    else:
        st.caption(f"Banco conectado. Notas salvas: {total}")
        return True
    return False


st.set_page_config(page_title="Comparador de compras", page_icon="🛒", layout="wide")

st.title("Comparador de compras")
if banco_pronto():
    engine = engine_compartilhada()
    importar, produtos, comparar, notas = st.tabs(
        ["Importar", "Produtos", "Comparar", "Notas"]
    )
    with importar:
        tela_importar.mostrar(engine)
    with produtos:
        tela_produtos.mostrar(engine)
    with comparar:
        tela_comparar.mostrar(engine)
    with notas:
        tela_notas.mostrar(engine)
