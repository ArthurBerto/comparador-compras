from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select

from comparador.modelos import Item, Loja, Nota
from comparador.nfce import ler_pdf
from comparador.notas import (
    NotaDuplicada,
    conferir,
    excluir_nota,
    nota_existe,
    salvar_nota,
)

PDF = Path(__file__).parent / "fixtures" / "nota.pdf"


@pytest.fixture(scope="module")
def nota():
    return ler_pdf(PDF.read_bytes())


def salvar(sessao, nota, **campos):
    padrao = {
        "loja_nome": "Mercado Fictício",
        "loja_tipo": "supermercado",
        "itens": nota.itens,
        "desconto": Decimal("0"),
        "origem": "pdf",
    }
    return salvar_nota(sessao, nota, **(padrao | campos))


def test_salva_nota_revisada(sessao, nota):
    assert not nota_existe(sessao, nota.chave_acesso)
    salvar(sessao, nota)
    assert nota_existe(sessao, nota.chave_acesso)

    salva = sessao.scalars(select(Nota)).one()
    assert salva.loja.nome == "Mercado Fictício"
    assert salva.origem == "pdf"
    assert [item.valor_total for item in salva.itens] == [
        Decimal("3.94"),
        Decimal("51.00"),
    ]


def test_recusa_nota_ja_salva(sessao, nota):
    salvar(sessao, nota)
    with pytest.raises(NotaDuplicada):
        salvar(sessao, nota)
    assert sessao.scalar(select(func.count(Nota.id))) == 1


def test_reaproveita_loja_sem_alterar(sessao, nota):
    salvar(sessao, nota)
    outra = replace(nota, chave_acesso="31" + "0" * 42)
    salvar(sessao, outra, loja_nome="Outro nome", loja_tipo="acougue")

    loja = sessao.scalars(select(Loja)).one()
    assert (loja.nome, loja.tipo) == ("Mercado Fictício", "supermercado")


def test_conferir(nota):
    zero = Decimal("0")
    assert conferir(nota.itens, zero, nota.valor_total) == []
    assert "difere do total" in conferir(nota.itens, zero, Decimal("50"))[0]
    assert conferir(nota.itens, Decimal("4.94"), Decimal("50")) == []

    errado = replace(nota.itens[0], quantidade=Decimal("2"))
    avisos = conferir([errado, nota.itens[1]], zero, nota.valor_total)
    assert len(avisos) == 1 and "BANANA" in avisos[0]


def test_excluir_nota_mantem_loja_enquanto_houver_outra(sessao, nota):
    salvar(sessao, nota)
    salvar(sessao, replace(nota, chave_acesso="31" + "0" * 42))
    primeira, segunda = sessao.scalars(select(Nota)).all()

    excluir_nota(sessao, primeira)
    assert sessao.scalar(select(func.count(Item.id))) == 2
    assert sessao.scalar(select(func.count(Loja.id))) == 1

    excluir_nota(sessao, segunda)
    assert sessao.scalar(select(func.count(Item.id))) == 0
    assert sessao.scalar(select(func.count(Loja.id))) == 0
