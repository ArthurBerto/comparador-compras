"""Fotos do SI5 Global. Nada aqui acessa a internet: chave e fotos são inventadas."""

import io
import json
from datetime import UTC, datetime, timedelta
from email.message import Message
from urllib.error import HTTPError

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from comparador import codigos, fotos
from comparador.modelos import FotoDoProduto

CODIGO = "7890000000017"
FOTO = "https://cdn3.si5.com.br/img/78/90/7890000000017.webp"
WEBP = b"RIFF\x10\x00\x00\x00WEBPVP8 foto inventada"
DADOS = {
    "codbar": CODIGO,
    "produto": "Arroz Branco Vale Fictício 2kg",
    "marca": "VALE FICTÍCIO",
    "categoria": "MERCEARIA",
    "imagem_url": FOTO,
}
ACHADO = json.dumps(DADOS).encode()


def erro(status):
    return HTTPError("", status, "", Message(), None)


@pytest.fixture
def responder(monkeypatch):
    """Finge as respostas do SI5 e guarda o que foi pedido."""
    monkeypatch.setenv("CHAVE_DO_SI5", "chave-inventada")
    pedidos = []

    def preparar(ficha, foto=WEBP):
        def abrir(pedido, timeout):
            pedidos.append(pedido)
            atual = ficha if "/api/" in pedido.full_url else foto
            if isinstance(atual, Exception):
                raise atual
            return io.BytesIO(atual)

        monkeypatch.setattr(codigos, "urlopen", abrir)
        return pedidos

    fotos._consultar_ficha.cache_clear()
    yield preparar
    fotos._consultar_ficha.cache_clear()


def test_cada_foto_gasta_uma_consulta_so(cliente, responder):
    pedidos = responder(ACHADO)
    for _ in range(2):
        resposta = cliente.get(f"/fotos/{CODIGO}")
        assert (resposta.status_code, resposta.content) == (200, WEBP)
        assert resposta.headers["content-type"] == "image/webp"
        fotos._consultar_ficha.cache_clear()  # como em outro servidor
    assert [p.full_url for p in pedidos] == [
        f"https://global.si5.com.br/api/produtos/{CODIGO}",
        FOTO,
    ]


def test_a_chave_so_vai_para_a_consulta(cliente, responder):
    pedidos = responder(ACHADO)
    cliente.get(f"/fotos/{CODIGO}")
    consulta, foto = pedidos
    # Fora de "headers", a chave não segue em um desvio para outro endereço.
    assert consulta.unredirected_hdrs == {"Authorization": "Bearer chave-inventada"}
    assert "Authorization" not in consulta.headers
    assert foto.header_items() == [("User-agent", "ComparadorDeCompras/1.0")]


@pytest.mark.parametrize(
    "ficha",
    [
        erro(404),
        b'{"imagem_url": null}',
        b'{"imagem_url": "https://outro.example/a.webp"}',
        b'{"imagem_url": "https://cdn3.si5.com.br@outro.example/a.webp"}',
        b'{"imagem_url": "https://cdn3.si5.com.br.outro.example/a.webp"}',
        b'{"imagem_url": "http://cdn3.si5.com.br/a.webp"}',
    ],
)
def test_sem_foto_so_procura_de_novo_depois_de_um_mes(
    engine, cliente, responder, ficha
):
    pedidos = responder(ficha)
    for _ in range(2):
        assert cliente.get(f"/fotos/{CODIGO}").status_code == 404
        fotos._consultar_ficha.cache_clear()
    assert len(pedidos) == 1

    antes = FotoDoProduto.buscada_em - timedelta(days=31)
    with Session(engine) as sessao:
        sessao.execute(update(FotoDoProduto).values(buscada_em=antes))
        sessao.commit()
    responder(ACHADO)
    assert cliente.get(f"/fotos/{CODIGO}").status_code == 200


@pytest.mark.parametrize(
    "ficha", [erro(401), erro(429), TimeoutError(), b"<html>", b"[]", b"{}"]
)
def test_falha_nao_fica_guardada(engine, cliente, responder, ficha):
    responder(ficha)
    assert cliente.get(f"/fotos/{CODIGO}").status_code == 502
    with Session(engine) as sessao:
        assert sessao.scalars(select(FotoDoProduto)).all() == []


def test_foto_que_falha_nao_gasta_outra_consulta(cliente, responder):
    responder(ACHADO, TimeoutError())
    assert cliente.get(f"/fotos/{CODIGO}").status_code == 502
    pedidos = responder(ACHADO)
    pedidos.clear()
    assert cliente.get(f"/fotos/{CODIGO}").status_code == 200
    assert [p.full_url for p in pedidos] == [FOTO]


@pytest.mark.parametrize("foto", [b"<html>", WEBP + b"0" * fotos.MAIOR_FOTO, erro(404)])
def test_arquivo_que_nao_serve(cliente, responder, foto):
    responder(ACHADO, foto)
    assert cliente.get(f"/fotos/{CODIGO}").status_code == 404


def test_sem_chave_ou_com_codigo_invalido_nao_consulta(cliente, responder, monkeypatch):
    pedidos = responder(ACHADO)
    assert cliente.get("/fotos/123").status_code == 422
    monkeypatch.delenv("CHAVE_DO_SI5")
    assert cliente.get(f"/fotos/{CODIGO}").status_code == 502
    assert pedidos == []


def test_guarda_o_nome_junto_com_a_foto(cliente, responder):
    pedidos = responder(ACHADO)
    ficha = f"/fichas/{CODIGO}"
    assert cliente.get(ficha).json() == {"produto": None}
    assert pedidos == []  # só lê o banco
    cliente.get(f"/fotos/{CODIGO}")
    assert cliente.get(ficha).json()["produto"] == {
        "nome": "Arroz Branco Vale Fictício 2kg",
        "marca": "VALE FICTÍCIO",
        "tamanho": "",
    }
    assert cliente.get("/fichas/123").status_code == 422


def test_foto_antiga_ganha_o_nome_sem_ser_baixada_de_novo(engine, cliente, responder):
    with Session(engine) as sessao:  # como antes de o site guardar o nome
        agora = datetime.now(UTC)
        sessao.add(FotoDoProduto(codigo=CODIGO, imagem=WEBP, buscada_em=agora))
        sessao.commit()
    responder(erro(429))
    assert cliente.get(f"/fotos/{CODIGO}").content == WEBP  # a foto continua valendo
    pedidos = responder(ACHADO)
    for _ in range(2):
        assert cliente.get(f"/fotos/{CODIGO}").content == WEBP
        fotos._consultar_ficha.cache_clear()
    assert len(pedidos) == 1 + 1  # a que falhou e a que trouxe o nome
    assert cliente.get(f"/fichas/{CODIGO}").json()["produto"]


def test_visitante_nao_ve_fotos(visitante):
    assert visitante.get(f"/fotos/{CODIGO}").headers["location"] == "/entrar"
