"""Testes do leitor com notas fictícias, geradas por tests/fixtures/gerar_notas.js."""

import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from comparador.nfce import (
    COLUNAS_ITENS,
    NotaInvalida,
    _ler_itens,
    _ler_quantidade,
    _ler_reais,
    chave_valida,
    ler_arquivo,
    ler_html,
    ler_pdf,
)

FIXTURES = Path(__file__).parent / "fixtures"


def ler(nome):
    return ler_pdf((FIXTURES / nome).read_bytes())


def test_le_nota_completa():
    nota = ler("nota.pdf")

    assert chave_valida(nota.chave_acesso)
    assert nota.cnpj == "0" * 14
    assert nota.loja_nome == "MERCADO FICTICIO LTDA"
    assert nota.data_emissao == date(2026, 1, 15)
    assert nota.valor_total == Decimal("54.94")
    assert [item.descricao for item in nota.itens] == [
        "BANANA FICTICIA",
        "ARROZ FICTICIO 5KG",
    ]
    banana = nota.itens[0]
    assert banana.quantidade == Decimal("0.79")
    assert banana.unidade == "KG"
    assert banana.preco_unitario == Decimal("4.99")
    assert banana.valor_total == Decimal("3.94")


def test_nao_guarda_o_destinatario():
    assert "PESSOA" not in repr(ler("nota.pdf"))


def test_le_varias_paginas_descricao_quebrada_e_milhar():
    nota = ler("nota_longa.pdf")

    assert len(nota.itens) == 60
    assert nota.itens[9].descricao == (
        "PRODUTO FICTICIO COM DESCRICAO MUITO COMPRIDA QUE OCUPA MAIS DE UMA "
        "LINHA NA TABELA IMPRESSA"
    )
    assert nota.itens[19].valor_total == Decimal("1234.50")
    assert sum(item.valor_total for item in nota.itens) == Decimal("1382")
    assert nota.valor_total == Decimal("1372")


def test_recusa_nota_cancelada():
    with pytest.raises(NotaInvalida, match="AUTORIZADA"):
        ler("nota_cancelada.pdf")


def test_recusa_arquivo_que_nao_e_pdf():
    with pytest.raises(NotaInvalida, match="PDF válido"):
        ler_pdf(b"isto nao e um pdf")


def linha(numero):
    return [numero, "PAO FICTICIO", "1.0000", "UN", "R$ 1,00", "R$ 1,00"]


def test_junta_itens_de_paginas_sem_cabecalho_repetido():
    itens = _ler_itens([[COLUNAS_ITENS, linha("1")], [linha("2"), linha("3")]])
    assert len(itens) == 3


def test_recusa_nota_com_item_perdido():
    with pytest.raises(NotaInvalida, match="todos os itens"):
        _ler_itens([[COLUNAS_ITENS, linha("1"), linha("3")]])


def test_chave_com_digito_errado_ou_letras():
    chave = ler("nota.pdf").chave_acesso
    outro_digito = str((int(chave[-1]) + 1) % 10)
    assert not chave_valida(chave[:-1] + outro_digito)

    com_letras = chave[:6] + "AB" + chave[8:-1]
    assert sum(chave_valida(com_letras + str(d)) for d in range(10)) == 1


@pytest.mark.parametrize("texto", ["", "4,99", "R$ 4.99", "R$ 1.23,00", "R$ -1,00"])
def test_recusa_valor_em_formato_inesperado(texto):
    with pytest.raises(NotaInvalida):
        _ler_reais(texto)


@pytest.mark.parametrize("texto", ["", "1,5", "1.000,5", "KG"])
def test_recusa_quantidade_em_formato_inesperado(texto):
    with pytest.raises(NotaInvalida):
        _ler_quantidade(texto)


def test_html_e_pdf_dao_o_mesmo_resultado():
    html = (FIXTURES / "nota.html").read_bytes()
    assert ler_html(html) == ler("nota.pdf")


def test_html_ignora_titulo_repetido_e_tabela_externa():
    html = (FIXTURES / "nota.html").read_text()
    html = html.replace("<td>", '<td><span class="ui-column-title">Título</span>')
    html = f"<table><tr><td>{html}</td></tr></table>"
    assert ler_html(html.encode()) == ler("nota.pdf")


def test_recusa_html_cancelado_ou_de_outra_pagina():
    html = (FIXTURES / "nota.html").read_text()
    with pytest.raises(NotaInvalida, match="AUTORIZADA"):
        ler_html(html.replace("AUTORIZADA", "CANCELADA").encode())
    with pytest.raises(NotaInvalida, match="Não reconheci"):
        ler_html(b"<html><p>Outra pagina</p></html>")


def ler_resumo(*trocas):
    pagina = (FIXTURES / "resumo.html").read_text()
    for antes, depois in trocas:
        assert antes in pagina
        pagina = pagina.replace(antes, depois)
    return ler_html(pagina.encode())


def test_le_o_resumo_do_qr_code():
    nota = ler_resumo()
    assert nota.chave_acesso == ler("nota.pdf").chave_acesso
    assert nota.loja_nome == "MERCADO FICTICIO LTDA"
    assert nota.data_emissao == date(2026, 1, 15)
    assert nota.valor_total == Decimal("1024.00")
    assert "PESSOA" not in repr(nota)

    pao, queijo, chocolate = nota.itens
    assert (pao.descricao, pao.unidade) == ("PAO FICTICIO 500G", "PT")
    assert (pao.quantidade, pao.preco_unitario) == (2, Decimal("8.58"))
    assert queijo.descricao == "QJO MUSS FICTICIO (FATIADO)"
    assert (queijo.quantidade, queijo.preco_unitario) == (Decimal("0.216"), 30)
    assert chocolate.valor_total == Decimal("1000.36")


def test_le_o_resumo_como_texto_puro():
    pagina = BeautifulSoup((FIXTURES / "resumo.html").read_text(), "html.parser")
    pagina.script.decompose()
    assert ler_html(pagina.get_text("\n")) == ler_resumo()
    em_linhas = re.sub(
        r"\s*\n\s*(?=\(|Qtde total de ítens:|UN:|Valor total R\$:)",
        "\t",
        pagina.get_text("\n"),
    )
    assert ler_html(em_linhas) == ler_resumo()


def test_texto_ignora_a_codificacao_declarada_na_pagina():
    pagina = (FIXTURES / "resumo.html").read_text()
    pagina = pagina.replace('charset="utf-8"', 'charset="iso-8859-1"')
    assert ler_html(pagina) == ler_resumo()


def test_resumo_desconta_so_uma_vez():
    com_desconto = "1024.00</strong></div><div>Descontos R$ <b>4,00</b></div><div><b>"
    assert ler_resumo(("1024.00", com_desconto)).valor_total == 1020
    liquido = com_desconto.replace("1024.00", "1020.00")
    assert ler_resumo(("1024.00", liquido)).valor_total == 1020


def test_resumo_acha_a_chave_no_link_do_qr_code():
    chave = ler_resumo().chave_acesso
    separada = " ".join(re.findall("....", chave))  # como aparece na página
    nota = ler_resumo(
        ("Chave de acesso", ""),
        (separada, "16"),
        ("</html>", f"</html> https://portal.exemplo/qrcode.xhtml?p={chave}|2|1|1|AB"),
    )
    assert nota.chave_acesso == chave


PONTUADA = (
    "31-26/01-",
    "00.000.000/0000-00",
    "-65-001-",
    "000.000.001",
    "-100.000.000-4",
)


@pytest.mark.parametrize(
    "na_pagina",
    [
        "".join(PONTUADA),
        # O Safari transforma os trechos com cara de telefone em links.
        "{}<a href='tel:0'>{}</a>{}<a href='tel:0'>{}</a>{}".format(*PONTUADA),
        "<a href='tel:0'>31-26/01-</a> - <b>{}</b>{}{}{}".format(*PONTUADA[1:]),
        "<input value='{}'>".format("".join(PONTUADA)),
    ],
)
def test_resumo_acha_a_chave_partida_pelo_safari(na_pagina):
    chave = ler_resumo().chave_acesso
    separada = " ".join(re.findall("....", chave))
    assert ler_resumo((separada, na_pagina)).chave_acesso == chave


def test_resumo_aceita_data_partida():
    assert ler_resumo(("15/01/2026", "<a>15/01</a>/2026")) == ler_resumo()


def test_erro_da_chave_mostra_so_o_formato():
    separada = " ".join(re.findall("....", ler_resumo().chave_acesso))
    with pytest.raises(NotaInvalida) as erro:
        ler_resumo((separada, "1234-56 FULANO"))
    assert "Formato encontrado: 0000-00 aaaaaa" in str(erro.value)


def test_resumo_sem_nome_da_loja_usa_o_cnpj():
    nota = ler_resumo(("00000000000000</a>", "11111111111111</a>"))
    assert nota.loja_nome == "CNPJ 00000000000000"


@pytest.mark.parametrize(
    ("antes", "depois", "erro"),
    [
        ("<strong>3</strong>", "<strong>4</strong>", "todos os itens"),
        ("0000 0004", "0000 0005", "chave de acesso"),
        ("15/01/2026", "15/02/2026", "data de emissão"),
        ("Consumidor:", "Situação: Cancelada", "cancelada"),
        ("0.216", "0.000", "Quantidade inválida"),
    ],
)
def test_resumo_recusa_leitura_incompleta(antes, depois, erro):
    with pytest.raises(NotaInvalida, match=erro):
        ler_resumo((antes, depois))


def test_reconhece_o_arquivo_pelo_conteudo():
    for nome, origem in (("nota.pdf", "pdf"), ("nota.html", "html")):
        assert ler_arquivo((FIXTURES / nome).read_bytes())[1] == origem
