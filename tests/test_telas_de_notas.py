from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from comparador.modelos import Apelido, Item, Loja, Nota
from comparador.notas import sugerir_tipo
from comparador.produtos import Escolha, padronizar
from web import acesso
from web.app import app
from web.comum import engine_compartilhada
from web.telas_de_notas import agrupar_por_mes

CHAVE = "chave-ficticia-usada-so-nos-testes-123"
FIXTURES = Path(__file__).parent / "fixtures"
RESUMO = (FIXTURES / "resumo.html").read_text()


@pytest.fixture
def visitante(engine, monkeypatch):
    monkeypatch.setenv("CHAVE_DE_ACESSO", CHAVE)
    engine_compartilhada.cache_clear()
    return TestClient(app, base_url="https://teste", follow_redirects=False)


@pytest.fixture
def cliente(visitante):
    visitante.post("/entrar", data={"chave": CHAVE})
    return visitante


def enviar_arquivo(cliente, nome):
    arquivo = (nome, (FIXTURES / nome).read_bytes())
    return cliente.post("/importar", files={"arquivo": arquivo}).json()


def enviar_do_atalho(cliente, pagina=RESUMO, chave=None):
    chave = acesso.chave_de_envio() if chave is None else chave
    return cliente.post("/api/notas", json={"chave": chave, "pagina": pagina})


def formulario(sessao, **trocas):
    nota = sessao.scalars(select(Nota)).one()
    dados = {
        "loja_nome": nota.loja.nome,
        "loja_tipo": nota.loja.tipo,
        "desconto": "0",
        "descricao": [i.descricao_original for i in nota.itens],
        "quantidade": [str(i.quantidade) for i in nota.itens],
        "unidade": [i.unidade for i in nota.itens],
        "preco_unitario": [str(i.preco_unitario) for i in nota.itens],
        "valor_total": [str(i.valor_total) for i in nota.itens],
    }
    return f"/notas/{nota.id}", dados | trocas


def test_atalho_salva_sem_login_e_responde_em_texto(visitante, sessao):
    resposta = enviar_do_atalho(visitante)
    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/plain")
    assert resposta.text == (
        "Nota salva: MERCADO FICTICIO LTDA, 15/01/2026, R$ 1.024,00, 3 itens. "
        "3 itens sem padronizar."
    )
    nota = sessao.scalars(select(Nota)).one()
    assert (nota.origem, nota.loja.tipo) == ("html", "supermercado")
    assert [item.unidade for item in nota.itens] == ["PT", "KG", "UN"]


@pytest.mark.parametrize("chave", ["", "errada", "ção", CHAVE])
def test_atalho_exige_a_chave_de_envio(visitante, sessao, chave):
    assert enviar_do_atalho(visitante, chave=chave).status_code == 401
    assert sessao.scalars(select(Nota)).all() == []


def test_atalho_nao_funciona_sem_chave_configurada(visitante, monkeypatch):
    monkeypatch.setenv("CHAVE_DE_ACESSO", "curta")
    assert enviar_do_atalho(visitante).status_code == 401


def test_chave_de_envio_nao_abre_o_site(visitante):
    chave = acesso.chave_de_envio()
    assert visitante.post("/entrar", data={"chave": chave}).status_code == 401
    visitante.cookies.set(acesso.COOKIE, chave)
    assert visitante.get("/notas").status_code == 303


def test_atalho_aceita_os_nomes_trocados_pelo_corretor(visitante):
    dados = {"Chave": acesso.chave_de_envio(), "Página": RESUMO}
    resposta = visitante.post("/api/notas", json=dados)
    assert resposta.text.startswith("Nota salva")


@pytest.mark.parametrize(
    ("dados", "explicacao"),
    [
        ({"pag": RESUMO}, "Campos recebidos: chave, pag."),
        ({"pagina": "https://portal.exemplo"}, "só um texto de 22 caracteres"),
        ({"pagina": "<HTML>captcha</HTML>"}, "Resolva o captcha"),
    ],
)
def test_atalho_diz_o_que_ajustar(visitante, dados, explicacao):
    chave = {"chave": acesso.chave_de_envio()}
    resposta = visitante.post("/api/notas", json=chave | dados)
    assert resposta.status_code == 422
    assert explicacao in resposta.text


def test_mesma_nota_por_caminhos_diferentes_nao_duplica(cliente, sessao):
    assert enviar_arquivo(cliente, "nota.pdf")["situacao"] == "salva"
    assert enviar_arquivo(cliente, "nota.html")["situacao"] == "repetida"
    assert "já estava salva" in enviar_do_atalho(cliente).text
    assert len(sessao.scalars(select(Nota)).all()) == 1


def test_nota_longa_entra_com_o_desconto_sugerido(cliente, sessao):
    resultado = enviar_arquivo(cliente, "nota_longa.pdf")
    assert resultado["situacao"] == "salva"
    assert "60 itens sem padronizar" in resultado["mensagem"]
    assert sessao.scalars(select(Nota.desconto)).one() == 10


def test_arquivo_invalido_nao_derruba_o_envio(cliente):
    assert enviar_arquivo(cliente, "nota_cancelada.pdf")["situacao"] == "erro"


def test_avisa_quando_os_valores_nao_batem(cliente):
    pagina = RESUMO.replace("1024.00", "1025.00")
    assert "Confira a nota no site" in enviar_do_atalho(cliente, pagina).text
    assert "Os valores não batem" in cliente.get("/notas").text
    assert "difere do total da nota em 1,00" in cliente.get("/notas/1").text


def test_filtra_as_notas_por_situacao(cliente, sessao):
    enviar_do_atalho(cliente)
    enviar_arquivo(cliente, "nota_longa.pdf")
    certa, errada = sessao.scalars(select(Nota).order_by(Nota.valor_total)).all()
    errada.valor_total += 5
    sessao.commit()

    todas = cliente.get("/notas").text
    assert f"/notas/{certa.id}" in todas
    assert f"/notas/{errada.id}" in todas
    conferir = cliente.get("/notas?situacao=conferir").text
    assert f"/notas/{certa.id}" not in conferir
    assert f"/notas/{errada.id}" in conferir


def test_soma_as_notas_de_cada_mes():
    def nota(dia, valor):
        return (Nota(data_emissao=dia, valor_total=valor), [], 0)

    linhas = [
        nota(date(2026, 2, 3), 10),
        nota(date(2026, 1, 30), 7),
        nota(date(2026, 1, 1), 5),
    ]
    assert [(mes, soma, len(n)) for mes, soma, n in agrupar_por_mes(linhas)] == [
        (date(2026, 2, 1), 10, 1),
        (date(2026, 1, 1), 12, 2),
    ]


def test_item_conhecido_ja_entra_padronizado(cliente, sessao):
    escolha = Escolha("PAO FICTICIO 500G", "PT", "Pão", "Padaria", "kg", 1)
    padronizar(sessao, [escolha])
    assert "2 itens sem padronizar" in enviar_do_atalho(cliente).text


def test_corrige_a_nota(cliente, sessao):
    enviar_do_atalho(cliente)
    padronizar(sessao, [Escolha("PAO CERTO", "UN", "Pão", "Padaria", "un", 1)])
    endereco, dados = formulario(sessao, loja_nome="Mercado Novo", loja_tipo="outro")
    dados["descricao"][0], dados["unidade"][0] = "PAO CERTO", "un"
    dados["preco_unitario"][0] = "8,58"

    resposta = cliente.post(endereco, data=dados)
    assert resposta.headers["location"] == f"{endereco}?salva=1"
    sessao.expire_all()
    item = sessao.scalars(select(Item).order_by(Item.id)).first()
    assert item.apelido_id == sessao.scalar(select(Apelido.id))
    assert sessao.scalars(select(Loja)).one().nome == "Mercado Novo"


@pytest.mark.parametrize(
    ("trocas", "aviso"),
    [
        ({"desconto": "abc"}, "Número inválido"),
        ({"loja_nome": " "}, "nome e o tipo da loja"),
        ({"loja_nome": ""}, "nome e o tipo da loja"),
        ({"desconto": ""}, "inválido"),
        ({"loja_tipo": "invalido"}, "nome e o tipo da loja"),
        ({"quantidade": ["1", "0", "1"]}, "Item 2: a quantidade"),
        ({"unidade": ["UN", "UN", " "]}, "Item 3"),
    ],
)
def test_correcao_invalida_mantem_o_que_foi_digitado(cliente, sessao, trocas, aviso):
    enviar_do_atalho(cliente)
    endereco, dados = formulario(sessao, **{"loja_nome": "DIGITADO"} | trocas)
    resposta = cliente.post(endereco, data=dados)
    assert resposta.status_code == 422
    assert aviso in resposta.text
    if "loja_nome" not in trocas:
        assert "DIGITADO" in resposta.text
    sessao.expire_all()
    assert sessao.scalars(select(Loja)).one().nome == "MERCADO FICTICIO LTDA"


def test_correcao_recusa_itens_a_menos(cliente, sessao):
    enviar_do_atalho(cliente)
    endereco, dados = formulario(sessao, unidade=["UN"])
    assert cliente.post(endereco, data=dados).status_code == 400


def test_exclui_a_nota(cliente, sessao):
    enviar_do_atalho(cliente)
    assert cliente.post("/notas/1/excluir").headers["location"] == "/notas"
    assert sessao.scalars(select(Nota)).all() == []
    assert cliente.get("/notas/1").status_code == 404
    assert "Nenhuma nota ainda" in cliente.get("/notas").text


def test_texto_da_nota_nao_vira_codigo(cliente):
    enviar_do_atalho(cliente, RESUMO.replace("PAO FICTICIO", "&lt;b&gt;PAO"))
    pagina = cliente.get("/notas/1").text
    assert "&lt;b&gt;PAO" in pagina
    assert "<b>PAO" not in pagina


def test_banco_fora_do_ar_mostra_pagina(cliente, monkeypatch):
    engine_compartilhada.cache_clear()
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:segredo@localhost:1/x")
    resposta = cliente.get("/notas", headers={"accept": "text/html"})
    assert resposta.status_code == 503
    assert "Não foi possível conectar" in resposta.text
    assert "segredo" not in resposta.text


def test_instrucoes_trazem_os_dados_do_atalho(cliente):
    pagina = cliente.get("/importar").text
    assert "https://teste/api/notas" in pagina
    assert acesso.chave_de_envio() in pagina
    assert CHAVE not in pagina


@pytest.mark.parametrize(
    ("nome", "tipo"),
    [
        ("SUPERMERCADOS FICTICIOS SA", "supermercado"),
        ("MERCADO DAS CARNES LTDA", "acougue"),
        ("Sacolão Fictício", "hortifruti"),
        ("LOJA FICTICIA", "outro"),
    ],
)
def test_sugere_o_tipo_da_loja(nome, tipo):
    assert sugerir_tipo(nome) == tipo
