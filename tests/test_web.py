import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.dados import popular
from web import acesso
from web.app import ARQUIVOS_DO_APARELHO, VERSAO_DO_SITE, app, regiao_do_banco
from web.comum import engine_compartilhada

CHAVE = "chave-ficticia-usada-so-nos-testes-123"


@pytest.fixture(autouse=True)
def preparar(monkeypatch):
    monkeypatch.setenv("CHAVE_DE_ACESSO", CHAVE)
    engine_compartilhada.cache_clear()


@pytest.fixture
def visitante():
    # https: o cookie de acesso não é enviado em conexões sem criptografia.
    return TestClient(app, base_url="https://teste", follow_redirects=False)


@pytest.fixture
def cliente(visitante):
    assert visitante.post("/entrar", data={"chave": CHAVE}).status_code == 303
    return visitante


@pytest.mark.parametrize(
    "caminho",
    ["/", "/precos.json", "/velocidade", "/docs", "/openapi.json", "/nao-existe"],
)
def test_visitante_so_ve_o_login(visitante, caminho):
    resposta = visitante.get(caminho)
    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/entrar"


def test_chave_errada_nao_entra(visitante):
    for chave in ("", "errada", CHAVE + "x", "ção"):
        resposta = visitante.post("/entrar", data={"chave": chave})
        assert resposta.status_code == 401
        assert "Chave incorreta" in resposta.text
        assert "set-cookie" not in resposta.headers


def test_entra_e_sai(engine, visitante):
    # Espaços em volta são comuns ao colar a chave no celular.
    resposta = visitante.post("/entrar", data={"chave": f" {CHAVE} "})
    cookie = resposta.headers["set-cookie"]
    assert all(regra in cookie for regra in ("HttpOnly", "Secure", "SameSite=lax"))
    assert CHAVE not in cookie

    assert visitante.get("/").status_code == 200
    assert visitante.get("/entrar").headers["location"] == "/"
    visitante.post("/sair")
    assert visitante.get("/").headers["location"] == "/entrar"


def test_recusa_cookie_adulterado_ou_vencido(monkeypatch):
    cookie = acesso.criar_cookie()
    assert acesso.cookie_valido(cookie)
    validade, assinatura = cookie.split(".")
    for falso in (None, "", "x", "1.é", f"{int(validade) + 1}.{assinatura}"):
        assert not acesso.cookie_valido(falso)

    monkeypatch.setattr(acesso.time, "time", lambda: int(validade) + 1)
    assert not acesso.cookie_valido(cookie)


def test_trocar_a_chave_desconecta_os_aparelhos(cliente, monkeypatch):
    monkeypatch.setenv("CHAVE_DE_ACESSO", "outra-chave-ficticia-usada-nos-testes")
    assert cliente.get("/").status_code == 303


@pytest.mark.parametrize("chave", [None, "", "curta"])
def test_sem_chave_segura_ninguem_entra(visitante, monkeypatch, chave):
    if chave is None:
        monkeypatch.delenv("CHAVE_DE_ACESSO")
    else:
        monkeypatch.setenv("CHAVE_DE_ACESSO", chave)
    assert visitante.get("/entrar").status_code == 503
    assert visitante.post("/entrar", data={"chave": chave or ""}).status_code == 503
    assert visitante.get("/").status_code == 303


def test_busca_abre_sem_depender_do_banco(cliente, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    assert "Buscar produto" in resposta.text


def test_lista_os_precos(engine, cliente):
    assert cliente.get("/precos.json").json() == {"itens": [], "codigos": {}}
    with Session(engine) as sessao:
        popular(sessao)
    itens = {i["nome"]: i for i in cliente.get("/precos.json").json()["itens"]}
    arroz = itens["Arroz"]
    assert arroz.pop("id").isdecimal()
    assert arroz == {
        "nome": "Arroz",
        "categoria": "Mercearia",
        "descricoes": ["ARROZ 5KG", "ARROZ 1KG"],
        "unidade": "kg",
        "padronizado": True,
        "busca": "arroz mercearia 5kg 1kg",
        "compras": [
            {
                "data": "2026-01-01",
                "loja": "Mercado Fictício",
                "preco": 5.0,
                "pago": 25.0,
                "embalagem": 5.0,
                "marca": None,
                "descricao": "ARROZ 5KG",
                "vendido": "UN",
                "quantidade": 1.0,
                "total": 25.0,
            },
            {
                "data": "2025-12-31",
                "loja": "Mercado Fictício",
                "preco": 6.0,
                "pago": 6.0,
                "embalagem": 1.0,
                "marca": None,
                "descricao": "ARROZ 1KG",
                "vendido": "UN",
                "quantidade": 1.0,
                "total": 6.0,
            },
        ],
    }
    assert itens["SEM PRODUTO"]["id"] == "SEM PRODUTO|UN"
    assert not itens["SEM PRODUTO"]["padronizado"]


def test_mostra_banco_conectado(engine, cliente):
    resposta = cliente.get("/velocidade")
    assert "Notas salvas: 0" in resposta.text
    assert resposta.headers["cache-control"] == "no-store"
    assert "default-src 'self'" in resposta.headers["content-security-policy"]


@pytest.mark.parametrize("caminho", ["/velocidade", "/precos.json"])
@pytest.mark.parametrize(
    ("endereco", "aviso"),
    [
        (None, "Banco não configurado"),
        ("postgresql://u:segredo@localhost:1/x", "Não foi possível conectar"),
        ("isto não é um endereço segredo", "formato inválido"),
    ],
)
def test_erro_de_banco_nao_revela_o_endereco(
    cliente, monkeypatch, caminho, endereco, aviso
):
    if endereco is None:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    else:
        monkeypatch.setenv("DATABASE_URL", endereco)
    resposta = cliente.get(caminho)
    assert resposta.status_code == 503
    assert aviso in resposta.text
    assert "segredo" not in resposta.text
    assert "localhost" not in resposta.text


def test_mostra_so_a_regiao_do_banco(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://u:s@ep-x-1.sa-east-1.aws.neon.tech/db"
    )
    assert regiao_do_banco() == "sa-east-1"
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://u:s@ep-x-1.c-2.us-east-1.aws.neon.tech/db"
    )
    assert regiao_do_banco() == "us-east-1"


def test_estilo_abre_sem_login(visitante):
    assert visitante.get("/static/estilo.css").status_code == 200


def test_aparelho_guarda_o_que_a_busca_precisa(cliente):
    sw = cliente.get("/sw.js")
    assert sw.headers["content-type"].startswith("text/javascript")
    assert f'"site-{VERSAO_DO_SITE}"' in sw.text
    assert "&#" not in sw.text
    for endereco in ARQUIVOS_DO_APARELHO:
        assert f'"{endereco}"' in sw.text
        assert cliente.get(endereco).status_code == 200
    # Tudo o que a página inicial carrega precisa estar guardado.
    usados = re.findall(r'(?:href|src)="(/static/[^"#]+)', cliente.get("/").text)
    assert {u for u in usados if not u.endswith(".png")} <= set(ARQUIVOS_DO_APARELHO)


def test_instalacao_nao_exige_login_nem_guarda_dados(visitante):
    assert visitante.get("/sw.js").status_code == 200
    assert "/precos.json" not in ARQUIVOS_DO_APARELHO
    manifesto = visitante.get("/static/app.webmanifest")
    assert manifesto.headers["content-type"] == "application/manifest+json"
    for icone in manifesto.json()["icons"]:
        assert visitante.get(icone["src"]).status_code == 200
    assert visitante.get("/static/icone-180.png").status_code == 200
