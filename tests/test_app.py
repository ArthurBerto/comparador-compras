from pathlib import Path

import pytest
import streamlit as st
from alembic import command
from streamlit.testing.v1 import AppTest

APP = Path(__file__).parent.parent / "streamlit_app.py"


@pytest.fixture(autouse=True)
def limpar_cache():
    st.cache_resource.clear()


def abrir_app():
    app = AppTest.from_file(str(APP)).run(timeout=30)
    assert not app.exception
    assert app.title[0].value == "Comparador de compras"
    return app


def test_avisa_sem_banco_configurado(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert "não configurado" in abrir_app().warning[0].value


def test_avisa_banco_inacessivel_sem_revelar_endereco(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:s@localhost:1/x")
    erro = abrir_app().error[0].value
    assert "Não foi possível conectar" in erro
    assert "localhost" not in erro


def test_avisa_quando_faltam_as_tabelas(engine, alembic_config):
    command.downgrade(alembic_config, "base")
    assert "Migrar banco" in abrir_app().error[0].value


def test_mostra_banco_conectado(engine):
    assert "Notas salvas: 0" in abrir_app().success[0].value
