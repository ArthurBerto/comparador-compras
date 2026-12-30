import re
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from comparador.comparacao import (
    explicar_por_categoria,
    gastar_por_categoria,
    gastar_por_mes,
    resumir,
)
from comparador.modelos import Apelido, Item, Nota, Produto
from comparador.produtos import CATEGORIAS
from tests.dados import popular
from web.app import app
from web.comum import engine_compartilhada, escolher_desenho
from web.telas_de_meses import desenhar_colunas

CHAVE = "chave-ficticia-usada-so-nos-testes-123"
DEZEMBRO, JANEIRO = date(2025, 12, 1), date(2026, 1, 1)


@pytest.fixture
def cliente(engine, monkeypatch):
    monkeypatch.setenv("CHAVE_DE_ACESSO", CHAVE)
    engine_compartilhada.cache_clear()
    cliente = TestClient(app, base_url="https://teste", follow_redirects=False)
    cliente.post("/entrar", data={"chave": CHAVE})
    return cliente


def texto(resposta):
    """O que se lê na página, sem as marcações."""
    assert resposta.status_code == 200
    return " ".join(re.sub(r"<[^>]+>", " ", resposta.text).split())


def linha(**trocas):
    return {
        "descricao": "SEM PRODUTO",
        "unidade": "UN",
        "produto": "Sabão",
        "marca": "Fictex",
        "categoria": "Limpeza",
        "unidade_base": "kg",
        "fator": "0,5",
    } | trocas


# Produtos


def test_padroniza_um_item(cliente, sessao):
    popular(sessao)
    assert "1 sem padronizar" in texto(cliente.get("/produtos"))
    resposta = cliente.post("/produtos", data=linha())
    assert resposta.headers["location"] == "/produtos?salvos=1"
    assert "1 item salvo." in texto(cliente.get("/produtos?salvos=1"))

    apelido = sessao.scalars(
        select(Apelido).where(Apelido.descricao_original == "SEM PRODUTO")
    ).one()
    assert (apelido.produto.nome_padrao, apelido.marca) == ("Sabão", "Fictex")
    assert apelido.fator_conversao == Decimal("0.5")
    assert not sessao.scalar(select(func.count()).where(Item.apelido_id.is_(None)))


def test_reenviar_o_formulario_nao_da_erro(cliente, sessao):
    popular(sessao)
    cliente.post("/produtos", data=linha())
    resposta = cliente.post("/produtos", data=linha(produto="Outro"))
    assert resposta.headers["location"] == "/produtos?salvos=0"
    assert not sessao.scalar(select(Produto).where(Produto.nome_padrao == "Outro"))


def test_palpite_so_e_salvo_depois_de_conferido(cliente, sessao):
    popular(sessao)
    dados = linha(confira="0")
    resposta = cliente.post("/produtos", data=dados)
    assert resposta.status_code == 422
    assert 'name="conferido"' in resposta.text  # a caixa continua na tela
    assert not sessao.scalar(select(Produto).where(Produto.nome_padrao == "Sabão"))

    resposta = cliente.post("/produtos", data=dados | {"conferido": "0"})
    assert resposta.headers["location"] == "/produtos?salvos=1"


@pytest.mark.parametrize(
    ("trocas", "aviso"),
    [
        ({"categoria": ""}, "Marque um item conferido"),
        ({"categoria": "Inventada"}, "escolha a categoria e a medida"),
        ({"unidade_base": "m"}, "escolha a categoria e a medida"),
        ({"produto": "  "}, "informe o produto"),
        ({"fator": "abc"}, "Número inválido"),
        ({"fator": "0"}, "quanto cada unidade contém"),
        ({"fator": "1000000"}, "quanto cada unidade contém"),
        ({"produto": "arroz"}, "já existe em Mercearia, medido em kg"),
    ],
)
def test_erro_mantem_o_que_foi_digitado(cliente, sessao, trocas, aviso):
    popular(sessao)
    dados = linha(**trocas)
    resposta = cliente.post("/produtos", data=dados)
    assert resposta.status_code == 422
    assert aviso in resposta.text
    assert f'value="{dados["produto"]}"' in resposta.text
    assert f'value="{dados["fator"]}"' in resposta.text
    assert sessao.scalar(select(func.count(Produto.id))) == 3


def test_recusa_formulario_incompleto(cliente, sessao):
    popular(sessao)
    dados = linha(fator=["1", "2"])
    assert cliente.post("/produtos", data=dados).status_code == 400


def test_filtra_os_pendentes_pelo_item_da_busca(cliente, sessao):
    popular(sessao)
    assert "SEM PRODUTO" in texto(cliente.get("/produtos?busca=sem+produto"))
    assert "Nenhum item" in texto(cliente.get("/produtos?busca=leite"))


def test_desfaz_uma_padronizacao(cliente, sessao):
    popular(sessao)
    id_ = sessao.scalar(select(Apelido.id).where(Apelido.descricao_original == "CARNE"))
    resposta = cliente.post(f"/produtos/{id_}/desfazer")
    assert resposta.headers["location"] == "/produtos"
    assert "2 sem padronizar" in texto(cliente.get("/produtos"))
    assert cliente.post(f"/produtos/{id_}/desfazer").status_code == 404


def test_edita_uma_padronizacao(cliente, sessao):
    popular(sessao)
    id_ = sessao.scalar(select(Apelido.id).where(Apelido.descricao_original == "CARNE"))
    endereco = f"/produtos/{id_}"
    assert endereco in cliente.get("/produtos?ver=catalogo").text
    pagina = cliente.get(endereco).text
    assert 'value="Carne"' in pagina

    dados = {
        "produto": "Patinho",
        "marca": "Fictex",
        "categoria": "Carnes",
        "unidade_base": "kg",
        "fator": "1",
    }
    erro = cliente.post(endereco, data=dados | {"fator": "x"})
    assert erro.status_code == 422
    assert 'value="Patinho"' in erro.text
    salvou = cliente.post(endereco, data=dados)
    assert salvou.headers["location"] == "/produtos?ver=catalogo&salvos=1"
    pagina = texto(cliente.get("/produtos?ver=catalogo"))
    assert "Patinho Carnes · por kg CARNE Fictex · 1 KG = 1 kg" in pagina
    assert cliente.get("/produtos/9999").status_code == 404


def test_abre_no_catalogo_quando_nada_falta(cliente, sessao):
    popular(sessao)
    cliente.post("/produtos", data=linha())
    pagina = cliente.get("/produtos")
    assert "sem padronizar" not in texto(pagina)
    assert 'class="catalogo"' in pagina.text


def test_toda_categoria_tem_ilustracao():
    desenhos = {escolher_desenho(categoria) for categoria in CATEGORIAS}
    assert len(desenhos) == len(CATEGORIAS)
    assert "sem-categoria" not in desenhos
    assert escolher_desenho("Descontos e acréscimos") == "sem-categoria"


# Meses


def test_compara_os_dois_ultimos_meses(cliente, sessao):
    popular(sessao)
    pagina = texto(cliente.get("/meses"))
    # 75 em dezembro, 131 em janeiro. Carne: 2 kg a 30 passam a 3 kg a 33.
    assert "Total de jan/2026 R$ 131,00" in pagina
    assert "▲ R$ 56,00 a mais que em dez/2025 (74,7%)" in pagina
    assert "Carnes ▲ +R$ 39,00 R$ 60,00 → R$ 99,00" in pagina
    assert "▲ 10,0%" in pagina
    assert "+R$ 7,50 +R$ 31,50" in pagina
    assert "só em jan/2026" in pagina
    assert "R$ 11,00 em itens sem padronizar" in pagina


def test_comparacao_invertida_mostra_reducao(cliente, sessao):
    popular(sessao)
    pagina = texto(cliente.get("/meses?antes=2026-01&depois=2025-12"))
    assert "▼ R$ 56,00 a menos que em jan/2026 (42,7%)" in pagina


@pytest.mark.parametrize("endereco", ["/meses", "/meses?antes=2025-12&depois=x"])
def test_um_so_mes_mostra_o_resumo(cliente, sessao, endereco):
    popular(sessao, meses=1)
    pagina = texto(cliente.get(endereco))
    assert "Só há notas de dez/2025" in pagina
    assert "Carnes R$ 60,00" in pagina
    assert "Carne Carnes 2 kg R$ 30,00/kg R$ 60,00" in pagina


def test_sem_notas_nem_produtos(cliente):
    assert "Nenhuma nota ainda" in texto(cliente.get("/meses"))
    assert "Nenhum item para padronizar" in texto(cliente.get("/produtos"))


def test_categorias_somam_o_total_pago(sessao):
    popular(sessao)
    antes, depois = resumir(sessao, DEZEMBRO), resumir(sessao, JANEIRO)
    assert sum(gastar_por_categoria(depois).values()) == depois.total_pago
    linhas = explicar_por_categoria(antes, depois).values()
    assert sum(v.total for v in linhas) == depois.total_pago - antes.total_pago
    assert all(
        v.total == v.efeito_preco + v.efeito_quantidade + v.entrou_ou_saiu
        for v in linhas
    )


def test_mes_sem_notas_aparece_zerado(sessao):
    popular(sessao)
    nota = sessao.scalars(select(Nota).where(Nota.data_emissao >= JANEIRO)).one()
    nota.data_emissao = date(2026, 2, 10)
    sessao.commit()
    assert gastar_por_mes(sessao) == [
        (DEZEMBRO, 75),
        (JANEIRO, 0),
        (date(2026, 2, 1), 131),
    ]


def test_colunas_proporcionais_e_rotulos_que_cabem():
    gastos = [(date(2025, mes, 1), Decimal(mes * 100)) for mes in range(1, 13)]
    colunas = desenhar_colunas(gastos, {date(2025, 6, 1), date(2025, 12, 1)})
    assert [c["rotulo"] for c in colunas if c["rotulo"]] == ["600", "1.200"]
    assert (colunas[5]["topo"], colunas[11]["topo"]) == (76, 26)
    assert all(c["rotulo"] for c in desenhar_colunas(gastos[:6], set()))
