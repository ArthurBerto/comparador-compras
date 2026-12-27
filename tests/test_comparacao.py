from datetime import date
from decimal import Decimal as D

import pytest

from comparador.comparacao import (
    Comparacao,
    Consumo,
    Variacao,
    comparar,
    escolher_medida,
    resumir,
    somar_por_categoria,
)
from tests.dados import popular

DEZEMBRO, JANEIRO = date(2025, 12, 1), date(2026, 1, 1)


def consumo(quantidade, gasto):
    return Consumo("Carne", "Carnes", "kg", D(quantidade), D(gasto))


def test_exemplo_do_plano():
    # 2 kg a R$ 30 passam a 3 kg a R$ 33.
    variacao = Comparacao(consumo("2", "60"), consumo("3", "99")).variacao
    assert variacao.total == D("39")
    assert variacao.efeito_preco == D("7.50")
    assert variacao.efeito_quantidade == D("31.50")


@pytest.mark.parametrize(
    ("antes", "depois", "preco", "quantidade"),
    [
        (("2", "20"), ("2", "24"), "4", "0"),  # só o preço mudou
        (("2", "20"), ("3", "30"), "0", "10"),  # só a quantidade mudou
        (("1", "10"), ("2", "10"), "-7.50", "7.50"),  # os efeitos se anulam
    ],
)
def test_separa_os_efeitos(antes, depois, preco, quantidade):
    variacao = Comparacao(consumo(*antes), consumo(*depois)).variacao
    assert variacao.efeito_preco == D(preco)
    assert variacao.efeito_quantidade == D(quantidade)


def test_soma_fecha_mesmo_com_dizimas():
    variacao = Comparacao(consumo("3", "10"), consumo("7", "22.22")).variacao
    assert variacao.efeito_preco + variacao.efeito_quantidade == D("12.22")


def test_item_em_um_so_mes_nao_tem_efeito_preco():
    entrou = Comparacao(None, consumo("1", "10"))
    saiu = Comparacao(consumo("1", "10"), None)
    assert entrou.variacao == Variacao(depois=D(10), entrou_ou_saiu=D(10))
    assert saiu.variacao == Variacao(antes=D(10), entrou_ou_saiu=D(-10))
    assert entrou.variacao_do_preco is None


def test_item_gratis_nao_tem_percentual():
    assert Comparacao(consumo("1", "0"), consumo("1", "5")).variacao_do_preco is None


def test_resumo_separa_meses_e_converte_embalagens(sessao):
    popular(sessao)
    dezembro, janeiro = resumir(sessao, DEZEMBRO), resumir(sessao, JANEIRO)
    assert (dezembro.total_pago, dezembro.ajustes) == (D(75), D(0))
    assert (janeiro.total_pago, janeiro.ajustes) == (D(131), D(-5))
    assert janeiro.sem_padronizar == D(2)

    arroz = {c.produto: c for c in janeiro.consumos.values()}["Arroz"]
    assert (arroz.quantidade, arroz.preco) == (D(5), D(5))


def test_compara_embalagens_diferentes_por_kg(sessao):
    popular(sessao)
    comparacoes = comparar(resumir(sessao, DEZEMBRO), resumir(sessao, JANEIRO))
    por_produto = {c.consumo.produto: c for c in comparacoes}

    # 1 kg a R$ 6 virou um pacote de 5 kg a R$ 25: o quilo ficou mais barato.
    arroz = por_produto["Arroz"]
    assert arroz.variacao_do_preco == pytest.approx(D("-16.6667"), abs=D("0.001"))
    assert arroz.variacao.efeito_preco == D("-3")
    assert arroz.variacao.efeito_quantidade == D("22")

    categorias = somar_por_categoria(comparacoes)
    assert categorias["Mercearia"] == Variacao(D(6), D(35), D(-3), D(22), D(10))
    assert categorias["Carnes"].total == D(39)


@pytest.mark.parametrize(
    ("unidade", "antes", "depois", "medida"),
    [
        ("kg", ("0.0415", "0.0415"), ("0.0415", "0.0415"), "0.0415"),
        ("kg", ("0.2", "0.2"), ("0.4", "0.4"), "0.1"),
        ("L", ("0.6", "0.6"), ("0.6", "2"), "1"),
        ("un", ("12", "12"), ("30", "30"), "1"),
        ("kg", None, ("5", "5"), "5"),
    ],
)
def test_escolhe_a_quantidade_do_preco(unidade, antes, depois, medida):
    meses = [
        faixa and Consumo("Item", "Mercearia", unidade, D(1), D(1), *map(D, faixa))
        for faixa in (antes, depois)
    ]
    assert escolher_medida(*meses) == D(medida)
