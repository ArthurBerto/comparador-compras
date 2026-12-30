"""Notas digitadas à mão. Todos os dados são fictícios."""

import re
from datetime import date, timedelta
from decimal import Decimal

import pytest
from alembic import command
from sqlalchemy import func, select

from comparador.modelos import Apelido, Item, Loja, Nota
from comparador.produtos import Escolha, padronizar
from tests.test_telas_de_notas import (
    RESUMO,
    enviar_do_atalho,
)


def item(descricao="Pera Fictícia", **trocas):
    return {
        "descricao": descricao,
        "quantidade": "0,504",
        "unidade": "KG",
        "preco_unitario": "10,00",
        "valor_total": "5,04",
    } | trocas


def digitar(cliente, **trocas):
    dados = {
        "loja_nome": "Açougue Exemplo",
        "loja_tipo": "acougue",
        "data": "2026-01-08",
        "valor_total": "5,04",
        "desconto": "",
        "chave": "",
        "itens": [item()],
    }
    return cliente.post("/notas", json=dados | trocas)


def test_salva_sem_chave_nem_cnpj(cliente, sessao):
    resposta = digitar(cliente)
    nota = sessao.scalars(select(Nota)).one()
    assert resposta.json() == {"endereco": f"/notas/{nota.id}?salva=1"}
    assert (nota.chave_acesso, nota.loja.cnpj, nota.origem) == (None, None, "digitada")
    assert (nota.data_emissao, nota.valor_total) == (date(2026, 1, 8), Decimal("5.04"))
    assert nota.itens[0].descricao_original == "PERA FICTÍCIA"
    assert "digitada" in cliente.get("/notas").text
    assert "Digitada" in cliente.get(f"/notas/{nota.id}").text


def test_usa_a_loja_e_a_descricao_ja_conhecidas(cliente, sessao):
    escolha = Escolha("PERA FICTICIA", "KG", "Pera", "Hortifrúti", "kg", Decimal(1))
    padronizar(sessao, [escolha])
    digitar(cliente, itens=[item("PERA FICTICIA")])
    digitar(cliente, loja_nome="acougue  exemplo", data="2026-01-09")

    assert sessao.scalar(select(func.count(Loja.id))) == 1
    apelido = sessao.scalar(select(Apelido.id))
    assert sessao.scalars(select(Item.apelido_id)).all() == [apelido, apelido]
    pagina = cliente.get("/notas/nova").text
    assert 'value="PERA FICTICIA" data-unidade="KG"' in pagina
    assert 'value="Açougue Exemplo" data-tipo="acougue"' in pagina


@pytest.mark.parametrize(
    ("trocas", "aviso"),
    [
        ({"itens": []}, "pelo menos um item"),
        ({"loja_nome": " "}, "nome e o tipo da loja"),
        ({"data": ""}, "Informe a data"),
        ({"data": f"{date.today() + timedelta(days=2)}"}, "no futuro"),
        ({"valor_total": ""}, "Informe o total"),
        ({"valor_total": "6,04"}, "difere do total da nota em 1,00"),
        ({"itens": [item(quantidade="5,04")]}, "não bate com o total do item"),
        ({"itens": [item(quantidade="")]}, "Número inválido"),
        ({"chave": "31" + "0" * 41 + "1"}, "chave de acesso não confere"),
    ],
)
def test_explica_o_que_falta_e_nao_salva(
    cliente,
    sessao,
    trocas,
    aviso,
):
    resposta = digitar(cliente, **trocas)
    assert resposta.status_code == 422
    assert aviso in resposta.json()["erro"]
    assert sessao.scalars(select(Nota)).all() == []


def test_total_antes_do_desconto_vira_o_total_pago(cliente, sessao):
    digitar(cliente, valor_total="5,04", desconto="1,04")
    assert sessao.scalars(select(Nota.valor_total)).one() == 4


def test_corrigir_o_desconto_corrige_o_total_pago(cliente, sessao):
    digitar(cliente)
    nota = sessao.scalars(select(Nota)).one()
    correcao = {
        "loja_nome": "Açougue Exemplo",
        "loja_tipo": "acougue",
        "descricao": "PERA FICTÍCIA",
        "quantidade": "0,504",
        "unidade": "KG",
        "preco_unitario": "10,00",
        "valor_total": "5,04",
        "desconto": "1,04",
    }
    for _ in range(2):  # salvar de novo não abate outra vez
        cliente.post(f"/notas/{nota.id}", data=correcao)
        sessao.refresh(nota)
        assert (nota.valor_total, nota.desconto) == (4, Decimal("1.04"))
    assert "difere do total" not in cliente.get(f"/notas/{nota.id}").text


def test_nao_salva_duas_vezes(cliente, sessao):
    digitar(cliente)
    resposta = digitar(cliente)
    assert resposta.status_code == 409
    assert "já está salva: Açougue Exemplo, 08/01/2026" in resposta.json()["erro"]
    assert digitar(cliente, data="2026-01-09").status_code == 200


@pytest.mark.parametrize("com_chave", [True, False])
def test_nota_digitada_que_depois_aparece_no_portal(
    cliente,
    sessao,
    com_chave,
):
    """Importa, guarda os dados, exclui, digita e importa de novo."""
    enviar_do_atalho(cliente)
    nota = sessao.scalars(select(Nota)).one()
    total = f"{nota.valor_total}"
    dados = {
        "loja_nome": nota.loja.nome,
        "data": f"{nota.data_emissao}",
        "valor_total": total,
        "chave": re.sub("(....)", r"\1 ", nota.chave_acesso) if com_chave else "",
        "itens": [item(quantidade="1", preco_unitario=total, valor_total=total)],
    }
    cnpj = nota.loja.cnpj
    cliente.post(f"/notas/{nota.id}/excluir")
    assert digitar(cliente, **dados).status_code == 200

    assert "já estava salva" in enviar_do_atalho(cliente, RESUMO).text
    sessao.expire_all()
    nota = sessao.scalars(select(Nota)).one()
    assert nota.origem == "digitada"
    assert nota.loja.cnpj == (cnpj if com_chave else None)


def test_chave_de_outro_mes(cliente, sessao):
    enviar_do_atalho(cliente)
    chave = sessao.scalar(select(Nota.chave_acesso))
    resposta = digitar(cliente, chave=chave, data="2020-01-01")
    assert "outro mês" in resposta.json()["erro"]


def test_digitar_exige_acesso(visitante, sessao):
    assert digitar(visitante).headers["location"] == "/entrar"
    assert sessao.scalars(select(Nota)).all() == []


def test_avisa_para_migrar_o_banco(cliente, sessao, engine, alembic_config):
    """O site novo vai ao ar antes de a migração rodar."""
    command.downgrade(alembic_config, "0003")
    resposta = digitar(cliente)
    assert resposta.status_code == 503
    assert "rode o workflow Migrar banco" in resposta.json()["erro"]
    command.upgrade(alembic_config, "head")
    assert digitar(cliente).status_code == 200
