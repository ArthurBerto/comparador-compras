"""Ponto de entrada do app."""

import os

import streamlit as st
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError, ProgrammingError

from comparador.banco import criar_engine
from comparador.modelos import Nota

engine_compartilhada = st.cache_resource(criar_engine)


def mostrar_situacao_do_banco() -> None:
    # As mensagens não incluem o erro original, que pode revelar o servidor.
    if not os.environ.get("DATABASE_URL"):
        st.warning("Banco não configurado: cadastre DATABASE_URL em Secrets.")
        return
    try:
        with engine_compartilhada().connect() as conexao:
            total = conexao.scalar(select(func.count(Nota.id)))
    except OperationalError:
        st.error("Não foi possível conectar ao banco. Confira DATABASE_URL.")
    except ProgrammingError:
        st.error("As tabelas não existem: rode o workflow Migrar banco no GitHub.")
    else:
        st.success(f"Banco conectado. Notas salvas: {total}")


st.set_page_config(page_title="Comparador de compras", page_icon="🛒")

st.title("Comparador de compras")
mostrar_situacao_do_banco()
st.info("Em construção: a importação de notas chega na etapa 3.")
