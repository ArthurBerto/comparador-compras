from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select

from comparador.modelos import Apelido, Item, Produto
from comparador.nfce import ler_pdf
from comparador.notas import salvar_nota
from comparador.produtos import (
    Escolha,
    PadronizacaoInvalida,
    desfazer,
    listar_apelidos,
    listar_pendentes,
    padronizar,
    sugerir,
)

PDF = Path(__file__).parent / "fixtures" / "nota.pdf"
ARROZ = Escolha("ARROZ FICTICIO 5KG", "UN", "Arroz", "Mercearia", "kg", Decimal("5"))
BANANA = Escolha("BANANA FICTICIA", "KG", "Banana", "Hortifrúti", "kg", Decimal("1"))


@pytest.fixture(scope="module")
def nota():
    return ler_pdf(PDF.read_bytes())


def salvar(sessao, nota):
    return salvar_nota(
        sessao,
        nota,
        loja_nome="Mercado Fictício",
        loja_tipo="supermercado",
        itens=nota.itens,
        desconto=Decimal("0"),
        origem="pdf",
    )


@pytest.mark.parametrize(
    ("descricao", "unidade", "produto", "base", "fator"),
    [
        ("ARROZ FICTICIO 5KG", "UN", "Arroz ficticio", "kg", "5"),
        ("CAFE FICTICIO 500 G", "UN", "Cafe ficticio", "kg", "0.5"),
        ("OLEO FICTICIO 900ML", "UN", "Oleo ficticio", "L", "0.9"),
        ("SUCO FICTICIO 1,5L", "UN", "Suco ficticio", "L", "1.5"),
        ("LEITE FICTICIO 12X1L", "CX", "Leite ficticio", "L", "12"),
        ("TOMATE", "KG", "Tomate", "kg", "1"),
        ("LINGUICA 5KG", "KG", "Linguica", "kg", "1"),
        ("ALFACE", "UN", "Alface", "un", "1"),
        ("COCADA 0G", "UN", "Cocada", "un", "1"),
        ("1KG", "UN", "1kg", "kg", "1"),
    ],
)
def test_sugerir(descricao, unidade, produto, base, fator):
    assert sugerir(descricao, unidade) == Escolha(
        descricao, unidade, produto, None, base, Decimal(fator)
    )


def test_item_conhecido_e_reconhecido_na_proxima_nota(sessao, nota):
    assert salvar(sessao, nota) == 2
    padronizar(sessao, [ARROZ, BANANA])
    assert listar_pendentes(sessao) == []

    assert salvar(sessao, replace(nota, chave_acesso="31" + "0" * 42)) == 0
    por_produto = sessao.execute(
        select(Produto.nome_padrao, func.sum(Item.quantidade * Apelido.fator_conversao))
        .join(Apelido, Apelido.id == Item.apelido_id)
        .join(Produto, Produto.id == Apelido.produto_id)
        .group_by(Produto.nome_padrao)
    ).all()
    # Duas notas com 2 pacotes de 5 kg e 0,79 kg de banana.
    assert dict(map(tuple, por_produto)) == {
        "Arroz": Decimal("20"),
        "Banana": Decimal("1.58"),
    }


def test_mesma_descricao_em_outra_unidade_fica_pendente(sessao, nota):
    padronizar(sessao, [replace(BANANA, unidade="UN", fator=Decimal("0.2"))])
    assert salvar(sessao, nota) == 2


def test_descricoes_diferentes_usam_o_mesmo_produto(sessao):
    pacote_menor = replace(ARROZ, descricao="ARROZ 1KG", produto=" arroz ", fator=1)
    padronizar(sessao, [ARROZ, pacote_menor])
    assert sessao.scalar(select(func.count(Produto.id))) == 1


def test_recusa_misturar_unidades_e_nao_salva_nada(sessao):
    padronizar(sessao, [ARROZ])
    por_pacote = replace(ARROZ, descricao="ARROZ PCT", unidade_base="un")
    with pytest.raises(PadronizacaoInvalida, match="medido em kg"):
        padronizar(sessao, [BANANA, por_pacote])
    assert [a.produto.nome_padrao for a in listar_apelidos(sessao)] == ["Arroz"]


def test_sugere_categoria_de_produto_existente(sessao, nota):
    padronizar(sessao, [replace(ARROZ, descricao="OUTRO", produto="Arroz Ficticio")])
    salvar(sessao, nota)
    arroz = listar_pendentes(sessao)[0]
    assert (arroz.produto, arroz.categoria) == ("Arroz Ficticio", "Mercearia")


def test_desfazer_devolve_itens_para_pendentes(sessao, nota):
    salvar(sessao, nota)
    padronizar(sessao, [ARROZ, BANANA])
    desfazer(sessao, listar_apelidos(sessao)[0])

    assert [p.descricao for p in listar_pendentes(sessao)] == [ARROZ.descricao]
    assert sessao.scalars(select(Produto.nome_padrao)).all() == ["Banana"]
