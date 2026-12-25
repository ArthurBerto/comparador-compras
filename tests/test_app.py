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


def test_avisa_quando_falta_migracao(engine, alembic_config):
    command.downgrade(alembic_config, "0001")
    assert "Banco desatualizado" in abrir_app().error[0].value


def test_mostra_banco_conectado(engine):
    assert "Notas salvas: 0" in abrir_app().caption[0].value


def test_importa_revisa_e_recusa_repetida(engine):
    pdf = (Path(__file__).parent / "fixtures" / "nota_longa.pdf").read_bytes()
    app = abrir_app()
    app.file_uploader[0].upload("nota.pdf", pdf, "application/pdf").run(timeout=30)
    assert not app.exception
    assert app.number_input[0].value == 10.0  # desconto sugerido
    assert not app.warning
    assert app.button[0].disabled  # falta escolher o tipo da loja

    app.selectbox[0].select("supermercado").run(timeout=30)
    app.button[0].click().run(timeout=30)
    assert not app.exception
    assert "60 itens" in app.success[0].value
    assert "Faltam padronizar: 60" in app.success[0].value

    app.file_uploader[0].upload("nota.pdf", pdf, "application/pdf").run(timeout=30)
    assert "já foi salva" in app.warning[0].value


def test_exclui_nota_pela_tela(engine):
    pdf = (Path(__file__).parent / "fixtures" / "nota.pdf").read_bytes()
    app = abrir_app()
    app.file_uploader[0].upload("nota.pdf", pdf, "application/pdf").run(timeout=30)
    app.selectbox[0].select("supermercado").run(timeout=30)
    app.button[0].click().run(timeout=30)

    app.selectbox[0].select_index(0).run(timeout=30)
    assert "54,94" in app.warning[0].value
    excluir = next(b for b in app.button if b.label == "Excluir definitivamente")
    excluir.click().run(timeout=30)
    assert not app.exception
    assert "Notas salvas: 0" in app.caption[0].value
