"""Ponto de entrada do app."""

import os

import streamlit as st

from comparador import tela_comparar, tela_importar, tela_notas, tela_produtos
from comparador.banco import BancoIndisponivel, conferir_banco, criar_engine

engine_compartilhada = st.cache_resource(criar_engine)


def banco_pronto() -> bool:
    """Mostra a situação do banco e diz se o app pode usá-lo."""
    if not os.environ.get("DATABASE_URL"):
        st.warning("Banco não configurado: cadastre DATABASE_URL em Secrets.")
        return False
    try:
        total = conferir_banco(engine_compartilhada())
    except BancoIndisponivel as erro:
        st.error(str(erro))
        return False
    st.caption(f"Banco conectado. Notas salvas: {total}")
    return True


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
