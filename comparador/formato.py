"""Conversões entre os valores do banco e a tela."""

from decimal import Decimal


def decimal(valor: float, casas: int) -> Decimal:
    return Decimal(f"{valor:.{casas}f}")


def reais(valor: Decimal) -> str:
    return escapar(f"R$ {valor:,.2f}".translate(str.maketrans(",.", ".,")))


def escapar(texto: str) -> str:
    """Evita que o Streamlit interprete $ como fórmula matemática."""
    return texto.replace("$", "\\$")
