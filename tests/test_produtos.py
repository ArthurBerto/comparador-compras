from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select

from comparador.codigos import ligar_ao_tipo, ligar_codigo
from comparador.modelos import Apelido, FotoDoProduto, Item, Produto
from comparador.nfce import ler_pdf
from comparador.notas import salvar_nota
from comparador.produtos import (
    Escolha,
    PadronizacaoInvalida,
    achar_tipo,
    desfazer,
    editar,
    listar_apelidos,
    listar_marcas,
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


# Marcas

LEITE = Escolha(
    "LTE INT ITAFICT 1L", "UN", "Leite integral", "Bebidas", "L", Decimal(1), "Itafict"
)
OUTRO_LEITE = replace(
    LEITE, descricao="LTE INT PORTO FICTICIO 1L", marca="Porto Fictício"
)
MARCAS = ["Itafict", "Porto Fictício", "Coca-Fict"]


@pytest.mark.parametrize(
    ("descricao", "produto", "marca"),
    [
        ("LTE INT ITAFICT 1L", "Lte int", "Itafict"),
        ("QJO PORTO FICTICIO KG", "Qjo kg", "Porto Fictício"),
        ("QJO MUSS PORTO FICT", "Qjo muss", "Porto Fictício"),  # cortada na nota
        ("QJO MUSS PORTO FICT 1KG", "Qjo muss porto fict", None),  # inteira
        ("PORTO VELHO", "Porto velho", None),
        ("COCA FICT 2L", "Coca fict", "Coca-Fict"),
        ("BANANA", "Banana", None),
    ],
)
def test_separa_a_marca_do_nome(descricao, produto, marca):
    escolha = sugerir(descricao, "UN", MARCAS)
    assert (escolha.produto, escolha.marca) == (produto, marca)


def comprar(sessao, nota, *descricoes):
    item = nota.itens[0]
    itens = [replace(item, descricao=d, unidade="UN") for d in descricoes]
    salvar(sessao, replace(nota, itens=itens))


def test_reconhece_o_produto_com_outra_marca(sessao, nota):
    queijo = Escolha(
        "QJO PORTO FICTICIO",
        "KG",
        "Queijo",
        "Frios",
        "kg",
        Decimal(1),
        "Porto Fictício",
    )
    padronizar(sessao, [LEITE, queijo])
    comprar(sessao, nota, "LTE INT PORTO FICTICIO 1L")
    (pendente,) = listar_pendentes(sessao)
    assert pendente == OUTRO_LEITE


def test_mesma_marca_com_outra_grafia_nao_se_repete(sessao):
    padronizar(sessao, [LEITE, replace(LEITE, descricao="OUTRO", marca=" ITAFICT ")])
    assert listar_marcas(sessao) == ["Itafict"]


@pytest.mark.parametrize("marca", [None, "", "  ", "-"])
def test_marca_e_opcional(sessao, marca):
    padronizar(sessao, [replace(LEITE, marca=marca)])
    assert listar_marcas(sessao) == []


# Palpites

TIPOS = [
    Produto(nome_padrao=nome)
    for nome in (
        "Arroz",
        "Leite",
        "Leite integral",
        "Detergente",
        "Farinha de trigo",
        "Sabão",
        "Sabonete",
        "Ovo",
        "Tomate",
    )
]


@pytest.mark.parametrize(
    ("nome", "tipo"),
    [
        ("Arroz fictex t1", "Arroz"),
        ("Lte uht int", "Leite integral"),
        ("Lte desn", "Leite"),
        ("Deterg neutro", "Detergente"),  # cortada
        ("Far trig", "Farinha de trigo"),
        ("Ovos bcos", "Ovo"),
        ("Bisc arroz", None),
        ("Farinha arroz", None),
        ("Molho tomate", None),
        ("Sab fictex", None),  # sabão ou sabonete?
        ("Trigo", None),
        ("", None),
    ],
)
def test_acha_o_tipo_pelas_palavras(nome, tipo):
    achado = achar_tipo(nome, TIPOS)
    assert (achado and achado.nome_padrao) == tipo


def test_palpite_pede_conferencia_e_vem_primeiro(sessao, nota):
    padronizar(sessao, [LEITE])
    comprar(sessao, nota, "ALFACE", "LTE UHT INT 1L", "LTE UHT INT")
    alface, sem_tamanho = listar_pendentes(sessao)[1:]
    palpite = listar_pendentes(sessao)[0]
    assert (palpite.produto, palpite.categoria) == ("Leite integral", "Bebidas")
    assert palpite.confira
    # Sem o tamanho, viraria "1 UN = 1 un" em um tipo medido em litros.
    assert (alface.categoria, sem_tamanho.categoria) == (None, None)


def test_codigo_lido_antes_da_compra_indica_o_tipo(sessao, nota):
    padronizar(sessao, [LEITE])
    leite = apelido(sessao, LEITE.descricao).produto_id
    ligar_ao_tipo(sessao, "7890000000017", leite, "Fictex", Decimal("0.5"))
    comprar(
        sessao, nota, "LTE UHT FICTEX 500ML", "LTE UHT FICTEX 1L", "SUCO FICTEX 500ML"
    )
    achados = {p.descricao: (p.produto, p.confira) for p in listar_pendentes(sessao)}
    assert achados == {
        "LTE UHT FICTEX 500ML": ("Leite integral", True),
        "LTE UHT FICTEX 1L": ("Lte uht", False),  # outro tamanho
        "SUCO FICTEX 500ML": ("Suco", False),  # outra coisa da mesma marca
    }


CODIGO = "7890000000017"


def ligar_com_ficha(sessao, descricao, nome, marca="FICTEX", categoria="MERCEARIA"):
    ligar_codigo(sessao, CODIGO, descricao, "UN")
    sessao.add(
        FotoDoProduto(
            codigo=CODIGO,
            buscada_em=datetime.now(UTC),
            nome=nome,
            marca=marca,
            categoria=categoria,
        )
    )
    sessao.commit()


def test_catalogo_completa_o_que_a_nota_nao_diz(sessao, nota):
    padronizar(sessao, [LEITE])
    comprar(sessao, nota, "LV INT FICT")
    ligar_com_ficha(sessao, "LV INT FICT", "Leite Integral Fictex 1L")
    (p,) = listar_pendentes(sessao)
    assert (p.produto, p.marca, p.categoria) == ("Leite integral", "Fictex", "Bebidas")
    assert (p.fator, p.unidade_base) == (1, "L")
    assert p.confira
    assert p.catalogo == "Leite Integral Fictex 1L"


def test_catalogo_sugere_um_tipo_novo(sessao, nota):
    comprar(sessao, nota, "MAC FICT 500G")
    ligar_com_ficha(sessao, "MAC FICT 500G", "Macarrão Fictex 1kg")
    (p,) = listar_pendentes(sessao)
    assert (p.produto, p.marca, p.categoria) == ("Macarrão", "Fictex", "Mercearia")
    assert p.fator == Decimal("0.5")  # o tamanho da nota vale mais
    assert p.confira


def test_catalogo_respeita_tipo_contado_em_unidades(sessao, nota):
    sabonete = Escolha("X", "UN", "Sabonete", "Higiene", "un", Decimal(1))
    padronizar(sessao, [sabonete])
    comprar(sessao, nota, "SABONETE")
    ligar_com_ficha(sessao, "SABONETE", "Sabonete Fictex 90g", categoria="Higiene")
    (p,) = listar_pendentes(sessao)
    assert (p.produto, p.unidade_base, p.fator) == ("Sabonete", "un", 1)


def test_categoria_desconhecida_fica_para_a_pessoa(sessao, nota):
    comprar(sessao, nota, "PILHA")
    ligar_com_ficha(sessao, "PILHA", "Pilha Fictex", marca="", categoria="ELETRO")
    (p,) = listar_pendentes(sessao)
    assert (p.produto, p.categoria, p.confira) == ("Pilha fictex", None, False)


def test_codigo_sem_ficha_e_marcas_diferentes_nao_completam(sessao, nota):
    comprar(sessao, nota, "ARROZ 1KG")
    ligar_codigo(sessao, CODIGO, "ARROZ 1KG", "UN")
    (p,) = listar_pendentes(sessao)
    assert (p.sem_ficha, p.catalogo) == ((CODIGO,), "")

    ligar_com_ficha(sessao, "ARROZ 1KG", "Arroz Fictex")
    ligar_codigo(sessao, "40170725", "ARROZ 1KG", "UN")
    agora = datetime.now(UTC)
    outra = {"nome": "Arroz Vale", "marca": "Vale", "categoria": "MERCEARIA"}
    sessao.add(FotoDoProduto(codigo="40170725", buscada_em=agora, **outra))
    sessao.commit()
    (p,) = listar_pendentes(sessao)
    assert (p.marca, p.catalogo) == (None, "")


# Editar


def apelido(sessao, descricao):
    return next(a for a in listar_apelidos(sessao) if a.descricao_original == descricao)


def test_editar_junta_marcas_em_um_produto(sessao, nota):
    antigo = replace(OUTRO_LEITE, produto="Leite porto ficticio", marca=None)
    padronizar(sessao, [LEITE, antigo])
    comprar(sessao, nota, antigo.descricao)
    editar(sessao, apelido(sessao, antigo.descricao), OUTRO_LEITE)

    assert sessao.scalars(select(Produto.nome_padrao)).all() == ["Leite integral"]
    assert listar_marcas(sessao) == ["Itafict", "Porto Fictício"]
    assert listar_pendentes(sessao) == []


def test_editar_nome_e_categoria_vale_para_o_produto_todo(sessao):
    padronizar(sessao, [LEITE, OUTRO_LEITE])
    novo = replace(
        LEITE, produto="LEITE INTEGRAL", categoria="Outros", fator=Decimal(2)
    )
    editar(sessao, apelido(sessao, LEITE.descricao), novo)
    (produto,) = sessao.scalars(select(Produto)).all()
    assert (produto.nome_padrao, produto.categoria.nome) == ("LEITE INTEGRAL", "Outros")
    assert apelido(sessao, LEITE.descricao).fator_conversao == 2
    assert apelido(sessao, OUTRO_LEITE.descricao).fator_conversao == 1


def test_editar_corrige_a_grafia_da_marca_em_todos(sessao):
    padronizar(sessao, [LEITE, replace(LEITE, descricao="OUTRO")])
    editar(sessao, apelido(sessao, "OUTRO"), replace(LEITE, marca="Itafíct"))
    assert listar_marcas(sessao) == ["Itafíct"]


def test_editar_nao_mistura_medidas(sessao):
    padronizar(sessao, [LEITE, OUTRO_LEITE])
    por_caixa = replace(LEITE, unidade_base="un")
    with pytest.raises(PadronizacaoInvalida, match="medidos em L"):
        editar(sessao, apelido(sessao, LEITE.descricao), por_caixa)


def test_editar_para_nome_que_so_muda_o_acento_de_outro(sessao):
    acucar = Escolha("A", "UN", "Açúcar", "Mercearia", "kg", Decimal(1))
    padronizar(sessao, [acucar, replace(acucar, descricao="B", produto="Acucar")])
    editar(sessao, apelido(sessao, "B"), acucar)
    assert sessao.scalars(select(Produto.nome_padrao)).all() == ["Açúcar"]
