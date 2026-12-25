"""Testes das regras garantidas pelo próprio banco. Todos os dados são fictícios."""

from datetime import date
from decimal import Decimal

import pytest
from alembic import command
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError

from comparador.modelos import Apelido, Categoria, Item, Loja, Nota, Produto

CHAVE = "31" + "0" * 42


def nova_loja(**campos):
    padrao = {"cnpj": "0" * 14, "nome": "Mercado Fictício", "tipo": "supermercado"}
    return Loja(**(padrao | campos))


def nova_nota(loja, **campos):
    padrao = {
        "chave_acesso": CHAVE,
        "loja": loja,
        "data_emissao": date(2026, 1, 15),
        "valor_total": Decimal("59.90"),
        "origem": "html",
    }
    return Nota(**(padrao | campos))


def novo_item(**campos):
    padrao = {
        "descricao_original": "CARNE FICTICIA KG",
        "quantidade": Decimal("1.2345"),
        "unidade": "KG",
        "preco_unitario": Decimal("48.52"),
        "valor_total": Decimal("59.90"),
    }
    return Item(**(padrao | campos))


def recusa(sessao, objeto, restricao):
    sessao.add(objeto)
    with pytest.raises(IntegrityError) as erro:
        sessao.commit()
    sessao.rollback()
    assert erro.value.orig.diag.constraint_name == restricao


def test_modelos_e_migracoes_estao_iguais(engine, alembic_config):
    command.check(alembic_config)


def test_migracao_pode_ser_desfeita(engine, alembic_config):
    command.downgrade(alembic_config, "base")
    assert inspect(engine).get_table_names() == ["alembic_version"]


def test_salva_nota_com_valores_exatos(sessao):
    sessao.add(nova_nota(nova_loja(), itens=[novo_item()]))
    sessao.commit()
    sessao.expire_all()

    nota = sessao.scalars(select(Nota)).one()
    assert nota.valor_total == Decimal("59.90")
    assert nota.desconto == Decimal("0")
    assert nota.itens[0].quantidade == Decimal("1.2345")
    assert nota.itens[0].produto_id is None


def test_recusa_nota_duplicada(sessao):
    loja = nova_loja()
    sessao.add(nova_nota(loja))
    sessao.commit()

    recusa(sessao, nova_nota(loja), "uq_notas_chave_acesso")
    assert sessao.scalar(select(func.count(Nota.id))) == 1


def test_aceita_cnpj_com_letras(sessao):
    cnpj = "AB" + "0" * 12
    chave = "310000" + cnpj + "0" * 24
    sessao.add(nova_nota(nova_loja(cnpj=cnpj), chave_acesso=chave))
    sessao.commit()


@pytest.mark.parametrize(
    ("campos", "restricao"),
    [
        ({"chave_acesso": "0" * 43}, "ck_notas_chave_valida"),
        ({"desconto": Decimal("-1")}, "ck_notas_desconto_nao_negativo"),
        ({"valor_total": Decimal("-1")}, "ck_notas_total_nao_negativo"),
        ({"origem": "foto"}, "ck_notas_origem_valida"),
    ],
)
def test_recusa_nota_invalida(sessao, campos, restricao):
    recusa(sessao, nova_nota(nova_loja(), **campos), restricao)


@pytest.mark.parametrize(
    ("campos", "restricao"),
    [
        ({"quantidade": Decimal("0")}, "ck_itens_quantidade_positiva"),
        ({"preco_unitario": Decimal("-1")}, "ck_itens_preco_nao_negativo"),
        ({"valor_total": Decimal("-1")}, "ck_itens_total_nao_negativo"),
    ],
)
def test_recusa_item_invalido(sessao, campos, restricao):
    nota = nova_nota(nova_loja(), itens=[novo_item(**campos)])
    recusa(sessao, nota, restricao)


def test_apagar_nota_apaga_os_itens(sessao):
    nota = nova_nota(nova_loja(), itens=[novo_item()])
    sessao.add(nota)
    sessao.commit()

    sessao.delete(nota)
    sessao.commit()
    assert sessao.scalar(select(func.count(Item.id))) == 0


def test_recusa_apelido_geral_repetido(sessao):
    categoria = Categoria(nome="Mercearia")
    sessao.add(categoria)
    sessao.flush()
    produto = Produto(nome_padrao="Arroz", categoria_id=categoria.id, unidade_base="kg")
    sessao.add(produto)
    sessao.flush()
    campos = {"descricao_original": "ARROZ FICTICIO 5KG", "produto_id": produto.id}
    sessao.add(Apelido(**campos, fator_conversao=Decimal("5")))
    sessao.commit()

    recusa(sessao, Apelido(**campos), "uq_apelidos_descricao_original")
