"""Conversões entre os valores do banco e a tela."""

import re
from decimal import Decimal


def decimal(valor: float, casas: int) -> Decimal:
    return Decimal(f"{valor:.{casas}f}")


def dinheiro(valor: Decimal) -> str:
    sinal = "−" if valor < 0 else ""
    return sinal + f"R$ {abs(valor):,.2f}".translate(str.maketrans(",.", ".,"))


def reais(valor: Decimal) -> str:
    """Valor em reais para o Streamlit."""
    return escapar(dinheiro(valor))


def numero(valor: Decimal, casas: int = 0) -> str:
    """Sem zeros sobrando: 0.7900 vira "0,79"; com 2 casas, 25.5000 vira "25,50"."""
    curto = valor.normalize()
    return f"{curto:.{max(casas, -curto.as_tuple().exponent)}f}".replace(".", ",")


def diferenca(valor: Decimal) -> str:
    """Sempre com sinal: "+R$ 3,00" ou "−R$ 3,00"."""
    return ("+" if valor > 0 else "") + dinheiro(valor)


def ler_numero(texto: str) -> Decimal:
    """Aceita "5,99", "5.99" e "1.234,56", como a tela do item."""
    limpo = re.sub(r"R\$|\s", "", texto)
    if "," in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,8}(\.[0-9]{1,6})?", limpo):
        raise ValueError(f"Número inválido: {texto}")
    return Decimal(limpo)


def escapar(texto: str) -> str:
    """Evita que o Streamlit interprete $ como fórmula matemática."""
    return texto.replace("$", "\\$")
