from decimal import Decimal

import pytest

from comparador.formato import dinheiro, ler_numero, numero, preco_por


@pytest.mark.parametrize(
    ("texto", "valor"),
    [("5,99", "5.99"), (" R$ 5.99 ", "5.99"), ("1.234,56", "1234.56"), ("0", "0")],
)
def test_le_numeros_digitados(texto, valor):
    assert ler_numero(texto) == Decimal(valor)


@pytest.mark.parametrize("texto", ["", "-1", "abc", "5,9,9", "1e3", "NaN", "9" * 9])
def test_recusa_numeros_invalidos(texto):
    with pytest.raises(ValueError, match="Número inválido"):
        ler_numero(texto)


def test_escreve_no_formato_brasileiro():
    assert dinheiro(Decimal("1234.5")) == "R$ 1.234,50"
    assert numero(Decimal("0.7900")) == "0,79"
    assert numero(Decimal("100")) == "100"
    assert numero(Decimal("0.00")) == "0"
    assert numero(Decimal("25.5000"), 2) == "25,50"
    assert numero(Decimal("0.0333"), 2) == "0,0333"


@pytest.mark.parametrize(
    ("preco", "quantidade", "unidade", "texto"),
    [
        ("30", "1", "kg", "R$ 30,00/kg"),
        ("59", "0.1", "kg", "R$ 5,90/100 g"),
        ("8.8", "0.6000", "L", "R$ 5,28 por 600 ml"),
        ("5", "5.000", "kg", "R$ 25,00 por 5 kg"),
        ("0.9", "12", "un", "R$ 10,80 por 12 un"),
    ],
)
def test_escreve_o_preco_com_a_quantidade(preco, quantidade, unidade, texto):
    assert preco_por(Decimal(preco), Decimal(quantidade), unidade) == texto
