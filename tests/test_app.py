from pathlib import Path

import pytest
import streamlit as st
from alembic import command
from sqlalchemy import select
from sqlalchemy.orm import Session
from streamlit.testing.v1 import AppTest

from comparador.modelos import Nota
from tests.dados import popular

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

    seletor = next(s for s in app.selectbox if s.label == "Excluir uma nota")
    seletor.select_index(0).run(timeout=30)
    assert any("54,94, será excluída" in a.value for a in app.warning)
    excluir = next(b for b in app.button if b.label == "Excluir definitivamente")
    excluir.click().run(timeout=30)
    assert not app.exception
    assert "Notas salvas: 0" in app.caption[0].value


def test_compara_dois_meses_pela_tela(engine):
    with Session(engine) as sessao:
        popular(sessao)
    app = abrir_app()

    assert app.metric[0].value == "R\\$ 131,00"
    assert app.metric[0].delta == "+56,00"
    tabela = next(d.value for d in app.dataframe if "Efeito preço" in d.value)
    total = tabela.set_index("Categoria").loc["Total"]
    assert (total["Antes"], total["Depois"], total["Variação"]) == (75, 131, 56)
    assert total["Variação"] == pytest.approx(
        total["Efeito preço"] + total["Efeito quantidade"] + total["Entrou ou saiu"]
    )


def test_mostra_resumo_com_um_so_mes(engine):
    with Session(engine) as sessao:
        popular(sessao, meses=1)
    app = abrir_app()

    assert "Só há notas de 12/2025" in app.info[0].value
    assert app.metric[0].value == "R\\$ 75,00"


def test_importa_html_e_registra_a_origem(engine):
    html = (Path(__file__).parent / "fixtures" / "nota.html").read_bytes()
    app = abrir_app()
    app.file_uploader[0].upload("nota.html", html, "text/html").run(timeout=30)
    app.selectbox[0].select("supermercado").run(timeout=30)
    app.button[0].click().run(timeout=30)

    assert not app.exception
    with Session(engine) as sessao:
        assert sessao.scalars(select(Nota.origem)).all() == ["html"]
