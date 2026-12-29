"""Testes das regras garantidas pelo próprio banco. Todos os dados são fictícios."""

from datetime import date
from decimal import Decimal

import pytest
from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from comparador.banco import BancoIndisponivel, conferir_banco
from comparador.modelos import (
    VERSAO_DO_BANCO,
    Apelido,
    Categoria,
    Item,
    Loja,
    Nota,
    Produto,
)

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
    assert nota.itens[0].apelido_id is None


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
        ({"chave_acesso": None}, "ck_notas_chave_presente"),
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


def test_recusa_apelido_repetido(sessao):
    produto = Produto(
        nome_padrao="Arroz", categoria=Categoria(nome="Mercearia"), unidade_base="kg"
    )
    campos = {"descricao_original": "ARROZ FICTICIO 5KG", "produto": produto}
    sessao.add(Apelido(**campos, unidade="UN", fator_conversao=Decimal("5")))
    sessao.add(Apelido(**campos, unidade="FD", fator_conversao=Decimal("30")))
    sessao.commit()

    recusa(sessao, Apelido(**campos, unidade="UN"), "uq_apelidos_descricao_original")


def test_versao_esperada_e_a_da_ultima_migracao(alembic_config):
    ultima = ScriptDirectory.from_config(alembic_config).get_current_head()
    assert ultima == VERSAO_DO_BANCO


def test_migracao_0002_preserva_notas_salvas(engine, alembic_config):
    command.downgrade(alembic_config, "0001")
    with engine.begin() as conexao:
        conexao.execute(
            text(
                "INSERT INTO lojas (cnpj, nome, tipo)"
                " VALUES (repeat('0', 14), 'Mercado Fictício', 'supermercado');"
                "INSERT INTO notas (chave_acesso, loja_id, data_emissao, valor_total,"
                " origem) SELECT '31' || repeat('0', 42), id, '2026-01-15', 10, 'pdf'"
                " FROM lojas;"
                "INSERT INTO itens (nota_id, descricao_original, quantidade, unidade,"
                " preco_unitario, valor_total)"
                " SELECT id, 'PAO FICTICIO', 2, 'UN', 5, 10 FROM notas;"
            )
        )
    command.upgrade(alembic_config, "head")

    with Session(engine) as sessao:
        item = sessao.scalars(select(Nota)).one().itens[0]
        assert (item.descricao_original, item.valor_total) == ("PAO FICTICIO", 10)


def test_migracao_0003_preserva_as_padronizacoes(engine, alembic_config):
    command.downgrade(alembic_config, "0002")
    with engine.begin() as conexao:
        conexao.execute(
            text(
                "INSERT INTO categorias (nome) VALUES ('Mercearia');"
                "INSERT INTO produtos (nome_padrao, categoria_id, unidade_base)"
                " SELECT 'Arroz', id, 'kg' FROM categorias;"
                "INSERT INTO apelidos (descricao_original, unidade, produto_id,"
                " fator_conversao) SELECT 'ARROZ 5KG', 'UN', id, 5 FROM produtos;"
            )
        )
    command.upgrade(alembic_config, "head")

    with Session(engine) as sessao:
        apelido = sessao.scalars(select(Apelido)).one()
        assert (apelido.produto.nome_padrao, apelido.marca) == ("Arroz", None)


def test_migracao_0004_nao_apaga_notas_digitadas_ao_voltar(
    engine, alembic_config, sessao
):
    loja = nova_loja(cnpj=None)
    sessao.add(nova_nota(loja, chave_acesso=None, origem="digitada"))
    sessao.commit()
    with pytest.raises(IntegrityError):
        command.downgrade(alembic_config, "0003")
    assert sessao.scalar(select(func.count(Nota.id))) == 1


@pytest.mark.parametrize("versao", ["base", "0001", "0002", "0003", "0004", "0005"])
def test_avisa_quando_falta_migracao(engine, alembic_config, versao):
    assert conferir_banco(engine) == 0
    command.downgrade(alembic_config, versao)
    with pytest.raises(BancoIndisponivel, match="Migrar banco"):
        conferir_banco(engine)
