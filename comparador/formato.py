"""Conversões entre os valores do banco e a tela."""

import re
import unicodedata
from decimal import Decimal


def dinheiro(valor: Decimal) -> str:
    sinal = "−" if valor < 0 else ""
    return sinal + f"R$ {abs(valor):,.2f}".translate(str.maketrans(",.", ".,"))


def numero(valor: Decimal, casas: int = 0) -> str:
    """Sem zeros sobrando: 0.7900 vira "0,79"; com 2 casas, 25.5000 vira "25,50"."""
    curto = valor.normalize()
    return f"{curto:.{max(casas, -curto.as_tuple().exponent)}f}".replace(".", ",")


def preco_por(preco: Decimal, quantidade: Decimal, unidade: str) -> str:
    """ "R$ 30,00/kg", "R$ 5,90/100 g" ou "R$ 12,98 por 220 g"."""
    valor = dinheiro(preco * quantidade)
    if quantidade == 1:
        return f"{valor}/{unidade}"
    ligacao = "/" if quantidade == Decimal("0.1") else " por "
    if quantidade < 1 and unidade != "un":
        quantidade, unidade = quantidade * 1000, {"kg": "g", "L": "ml"}[unidade]
    return f"{valor}{ligacao}{numero(quantidade)} {unidade}"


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


def normalizar(texto: str) -> str:
    """Sem acentos, maiúsculas ou pontuação. A busca na tela faz o mesmo."""
    decomposto = unicodedata.normalize("NFD", texto.lower())
    sem_acentos = "".join(c for c in decomposto if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sem_acentos).split())
