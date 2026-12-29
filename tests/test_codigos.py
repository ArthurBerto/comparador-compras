"""Códigos de barras. Os códigos são inventados e nenhum teste acessa a internet."""

import io
import json
import re
from email.message import Message
from urllib.error import HTTPError, URLError

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from comparador import codigos
from comparador.codigos import CodigoInvalido, ProdutoConsultado, ler_codigo
from comparador.modelos import CodigoDeBarras
from comparador.produtos import desfazer, listar_apelidos
from tests.dados import popular
from web.app import ARQUIVOS_DO_LEITOR, LEITOR

CODIGO = "7890000000017"
ARROZ = {"codigo": CODIGO, "descricao": "ARROZ 5KG", "unidade": "UN"}


@pytest.fixture
def compras(engine):
    with Session(engine) as sessao:
        popular(sessao)


@pytest.fixture
def responder(monkeypatch):
    """Finge a resposta do Open Food Facts e guarda o que foi pedido."""
    pedidos = []

    def preparar(resposta):
        def abrir(pedido, timeout):
            pedidos.append(pedido)
            atual = resposta
            if isinstance(resposta, dict):  # uma para a consulta e outra para a foto
                atual = resposta["foto" if ".jpg" in pedido.full_url else "produto"]
            if isinstance(atual, Exception):
                raise atual
            return io.BytesIO(atual)

        monkeypatch.setattr(codigos, "urlopen", abrir)
        return pedidos

    codigos.consultar.cache_clear()
    yield preparar
    codigos.consultar.cache_clear()


@pytest.mark.parametrize(
    ("texto", "codigo"),
    [
        (CODIGO, CODIGO),
        (" 789 0000 000017 ", CODIGO),
        ("40170725", "40170725"),
        ("036000291452", "0036000291452"),  # UPC de 12 números
    ],
)
def test_le_codigos_validos(texto, codigo):
    assert ler_codigo(texto) == codigo


@pytest.mark.parametrize(
    ("texto", "motivo"),
    [
        ("", "inválido"),
        ("7890000000018", "inválido"),  # dígito verificador errado
        ("789000000001", "inválido"),
        ("٧٨٩٠٠٠٠٠٠٠٠١٧", "inválido"),
        ("2000000000008", "própria loja"),  # etiqueta de balança
    ],
)
def test_recusa_codigos_que_nao_servem(texto, motivo):
    with pytest.raises(CodigoInvalido, match=motivo):
        ler_codigo(texto)


def test_liga_o_codigo_e_corrige_a_escolha(compras, cliente):
    assert cliente.get("/precos.json").json()["codigos"] == {}
    assert cliente.post("/codigos", data=ARROZ).status_code == 200
    lista = cliente.get("/precos.json").json()
    assert lista["codigos"] == {CODIGO: ["ARROZ 5KG", "UN"]}
    # A tela encontra a compra por estes dois campos.
    arroz = next(i for i in lista["itens"] if i["nome"] == "Arroz")
    assert [(c["descricao"], c["vendido"]) for c in arroz["compras"]] == [
        ("ARROZ 5KG", "UN"),
        ("ARROZ 1KG", "UN"),
    ]

    cliente.post("/codigos", data=ARROZ | {"descricao": "ARROZ 1KG"})
    assert cliente.get("/precos.json").json()["codigos"] == {
        CODIGO: ["ARROZ 1KG", "UN"]
    }


@pytest.mark.parametrize(
    "campos",
    [{"codigo": "123"}, {"descricao": "NUNCA COMPRADO"}, {"unidade": "KG"}],
)
def test_recusa_ligacao_invalida(engine, compras, cliente, campos):
    resposta = cliente.post("/codigos", data=ARROZ | campos)
    assert resposta.status_code == 422
    assert resposta.json()["erro"]
    with Session(engine) as sessao:
        assert sessao.scalar(select(func.count()).select_from(CodigoDeBarras)) == 0


def test_desfazer_a_padronizacao_nao_perde_o_codigo(engine, compras, cliente):
    cliente.post("/codigos", data=ARROZ)
    with Session(engine) as sessao:
        for apelido in listar_apelidos(sessao):
            desfazer(sessao, apelido)
    lista = cliente.get("/precos.json").json()
    assert lista["codigos"] == {CODIGO: ["ARROZ 5KG", "UN"]}
    assert "ARROZ 5KG" in [item["nome"] for item in lista["itens"]]


def test_consulta_o_nome_sem_enviar_nada_pessoal(cliente, responder):
    pedidos = responder(
        json.dumps(
            {
                "product": {
                    "product_name": "Rice",
                    "product_name_pt": " Arroz  Fictício ",
                    "brands": "Marca Inventada",
                    "quantity": "5 kg",
                }
            }
        ).encode()
    )
    assert cliente.get(f"/codigos/{CODIGO}").json() == {
        "produto": {
            "nome": "Arroz Fictício",
            "marca": "Marca Inventada",
            "tamanho": "5 kg",
            "foto": False,
        }
    }
    [pedido] = pedidos
    assert pedido.full_url.startswith(
        f"https://world.openfoodfacts.org/api/v3/product/{CODIGO}?"
    )
    assert pedido.header_items() == [("User-agent", "ComparadorDeCompras/1.0")]


def test_aceita_resposta_incompleta(responder):
    responder(b'{"product": {"product_name": "Cafe", "brands": ["A", "B"]}}')
    assert codigos.consultar(CODIGO) == ProdutoConsultado("Cafe", "A, B", "")


@pytest.mark.parametrize(
    "resposta",
    [
        b'{"status": "failure"}',
        b'{"product": {"quantity": "1 kg"}}',
        HTTPError("", 404, "", Message(), None),
    ],
)
def test_produto_fora_do_banco_aberto(cliente, responder, resposta):
    responder(resposta)
    assert cliente.get(f"/codigos/{CODIGO}").json() == {"produto": None}


@pytest.mark.parametrize(
    "resposta",
    [
        HTTPError("", 429, "", Message(), None),
        URLError("sem rede"),
        TimeoutError(),
        b"<html>",
        b"[]",
    ],
)
def test_avisa_quando_a_consulta_falha(cliente, responder, resposta):
    responder(resposta)
    assert cliente.get(f"/codigos/{CODIGO}").status_code == 502


def test_codigo_invalido_nao_gera_consulta(cliente, responder):
    pedidos = responder(b"{}")
    assert cliente.get("/codigos/123").status_code == 422
    assert pedidos == []


def test_visitante_nao_usa_os_codigos(visitante):
    for resposta in (
        visitante.get(f"/codigos/{CODIGO}"),
        visitante.get(f"/fotos/{CODIGO}"),
        visitante.post("/codigos", data=ARROZ),
    ):
        assert resposta.headers["location"] == "/entrar"


FOTO = "https://images.openfoodfacts.org/images/products/789/000/000/0017/"
JPEG = b"\xff\xd8\xff foto inventada"


def com_foto(**campos) -> bytes:
    return json.dumps({"product": {"product_name": "Arroz"} | campos}).encode()


def test_mostra_a_foto_em_portugues_com_uma_consulta_so(cliente, responder):
    produto = com_foto(
        selected_images={"front": {"small": {"pt": FOTO + "front_pt.3.200.jpg"}}},
        image_front_small_url=FOTO + "front_en.1.200.jpg",
    )
    pedidos = responder({"produto": produto, "foto": JPEG})
    assert cliente.get(f"/codigos/{CODIGO}").json()["produto"]["foto"] is True
    resposta = cliente.get(f"/fotos/{CODIGO}")
    assert (resposta.status_code, resposta.content) == (200, JPEG)
    assert resposta.headers["content-type"] == "image/jpeg"
    assert [p.full_url for p in pedidos[1:]] == [FOTO + "front_pt.3.200.jpg"]
    assert pedidos[1].header_items() == [("User-agent", "ComparadorDeCompras/1.0")]


def test_sem_foto_em_portugues_usa_a_principal(responder):
    endereco = FOTO + "front_en.1.200.jpg"
    produto = com_foto(selected_images=[], image_front_small_url=endereco)
    responder({"produto": produto, "foto": JPEG})
    assert codigos.consultar(CODIGO).foto == endereco
    assert codigos.baixar_foto(CODIGO) == JPEG


@pytest.mark.parametrize(
    "endereco",
    [
        None,
        7,
        "http://images.openfoodfacts.org/images/a.jpg",
        "https://outro.example/images/a.jpg",
        "https://images.openfoodfacts.org.outro.example/a.jpg",
        "https://images.openfoodfacts.org@outro.example/a.jpg",
    ],
)
def test_so_baixa_fotos_do_open_food_facts(cliente, responder, endereco):
    pedidos = responder(com_foto(image_front_small_url=endereco))
    assert cliente.get(f"/fotos/{CODIGO}").status_code == 404
    assert len(pedidos) == 1


@pytest.mark.parametrize(
    ("foto", "status"),
    [
        (b"<html>", 404),
        (JPEG + b"0" * codigos.MAIOR_FOTO, 404),
        (HTTPError("", 404, "", Message(), None), 404),
        (HTTPError("", 429, "", Message(), None), 502),
        (TimeoutError(), 502),
    ],
)
def test_foto_que_nao_serve(cliente, responder, foto, status):
    produto = com_foto(image_front_small_url=FOTO + "front_pt.3.200.jpg")
    responder({"produto": produto, "foto": foto})
    assert cliente.get(f"/fotos/{CODIGO}").status_code == status


def test_foto_de_codigo_invalido_nao_gera_consulta(cliente, responder):
    pedidos = responder(b"{}")
    assert cliente.get("/fotos/123").status_code == 422
    assert pedidos == []


def test_leitor_fica_guardado_no_aparelho(cliente):
    sw = cliente.get("/sw.js").text
    assert f'"leitor-{LEITOR}"' in sw
    for endereco in ARQUIVOS_DO_LEITOR:
        assert f'"{endereco}"' in sw
        assert cliente.get(endereco).status_code == 200
    assert cliente.get(endereco).headers["content-type"] == "application/wasm"
    # A pasta com a versão aparece no Python e no JavaScript.
    camera = cliente.get("/static/camera.js").text
    assert re.search(r'PASTA = "(.+)"', camera)[1] == f"/static/{LEITOR}"
