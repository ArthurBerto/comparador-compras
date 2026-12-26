from decimal import Decimal

import pytest

from comparador.formato import dinheiro, ler_numero, numero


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
