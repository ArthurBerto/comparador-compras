from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from comparador.busca import ABREVIACOES, listar_precos, normalizar
from comparador.modelos import Item, Loja, Nota
from comparador.produtos import Escolha, padronizar
from tests.dados import popular


@pytest.fixture
def itens(sessao):
    popular(sessao)
    return {item.nome: item for item in listar_precos(sessao)}


def comprar(
    sessao, descricao, valor, data=date(2026, 2, 1), quantidade=1, unitario=None
):
    loja = sessao.scalar(select(Loja)) or Loja(
        cnpj="1" * 14, nome="Mercado Fictício", tipo="supermercado"
    )
    numero = sessao.query(Nota).count()
    sessao.add(
        Nota(
            chave_acesso="31" + str(900 + numero).zfill(42),
            loja=loja,
            data_emissao=data,
            valor_total=valor,
            origem="pdf",
            itens=[
                Item(
                    descricao_original=descricao,
                    quantidade=quantidade,
                    unidade="UN",
                    preco_unitario=unitario or Decimal(valor) / quantidade,
                    valor_total=valor,
                )
            ],
        )
    )
    sessao.commit()


def test_normaliza_como_a_tela():
    assert normalizar("  AÇÚCAR C/Baunilha ") == "acucar c baunilha"


def test_abreviacoes_sao_escritas_como_a_busca_as_procura():
    assert all(chave == normalizar(chave) for chave in ABREVIACOES)


def test_mostra_a_ultima_compra_por_unidade_base(itens):
    ultima = itens["Arroz"].compras[0]
    assert (ultima.data, ultima.loja) == (date(2026, 1, 1), "Mercado Fictício")
    # Pacote de 5 kg por R$ 25,00.
    assert (ultima.preco, ultima.pago, ultima.embalagem) == (5, 25, 5)


def test_junta_as_embalagens_do_mesmo_produto(itens):
    arroz = itens["Arroz"]
    assert [compra.preco for compra in arroz.compras] == [5, 6]
    assert arroz.descricoes == ["ARROZ 5KG", "ARROZ 1KG"]


def test_preco_por_unidade_vendida_nao_soma_as_quantidades(itens):
    carne = itens["Carne"].compras[0]  # 3 kg por R$ 99,00
    assert (carne.preco, carne.pago) == (33, 33)


def test_o_arredondamento_do_total_nao_muda_o_preco(sessao):
    quilo = {"unitario": Decimal("2.99")}
    comprar(sessao, "LARANJA", "2.56", quantidade=Decimal("0.857"), **quilo)
    comprar(sessao, "LARANJA", "3.69", quantidade=Decimal("1.235"), **quilo)
    (laranja,) = listar_precos(sessao)
    assert {compra.preco for compra in laranja.compras} == {Decimal("2.99")}
    assert [(c.quantidade, c.total) for c in laranja.compras] == [
        (Decimal("1.235"), Decimal("3.69")),
        (Decimal("0.857"), Decimal("2.56")),
    ]


def test_o_total_decide_quando_nao_bate_com_o_preco_unitario(sessao):
    comprar(sessao, "CAFE FICTICIO", "18", quantidade=2, unitario=Decimal(10))
    (cafe,) = listar_precos(sessao)
    assert cafe.compras[0].preco == 9


def test_item_sem_padronizar_usa_o_tamanho_da_descricao(sessao):
    comprar(sessao, "LTE INT FICTICIO 500ML", "3")
    (item,) = listar_precos(sessao)
    assert not item.padronizado
    assert (item.unidade, item.compras[0].preco) == ("L", 6)


def test_leite_encontra_lte_antes_e_depois_de_padronizar(sessao):
    comprar(sessao, "LTE INT FICTICIO 1L", "5")
    (pendente,) = listar_precos(sessao)
    assert "leite" in pendente.texto_de_busca.split()

    padronizar(
        sessao,
        [Escolha("LTE INT FICTICIO 1L", "UN", "Bebida", "Outros", "L", Decimal(1))],
    )
    (produto,) = listar_precos(sessao)
    assert produto.nome == "Bebida"
    assert {"leite", "integral", "lte", "outros"} <= set(produto.texto_de_busca.split())


def test_brinde_nao_vira_ultimo_preco(sessao):
    comprar(sessao, "CAFE FICTICIO", "10")
    comprar(sessao, "CAFE FICTICIO", "0", data=date(2026, 3, 1))
    (item,) = listar_precos(sessao)
    assert [compra.preco for compra in item.compras] == [10]


def test_ordena_pela_compra_mais_recente(sessao):
    comprar(sessao, "ANTIGO", "1", data=date(2026, 1, 1))
    comprar(sessao, "NOVO", "1", data=date(2026, 2, 1))
    assert [item.nome for item in listar_precos(sessao)] == ["NOVO", "ANTIGO"]


def test_marcas_ficam_no_mesmo_produto_e_entram_na_busca(sessao):
    comprar(sessao, "LTE ITAF", "5")
    comprar(sessao, "LTE OUTRA", "6", data=date(2026, 3, 1))
    leite = Escolha("LTE ITAF", "UN", "Leite", "Bebidas", "L", Decimal(1), "Itafict")
    outro = Escolha("LTE OUTRA", "UN", "Leite", "Bebidas", "L", Decimal(1))
    padronizar(sessao, [leite, outro])
    (item,) = listar_precos(sessao)
    assert [compra.marca for compra in item.compras] == [None, "Itafict"]
    assert "itafict" in item.texto_de_busca.split()
