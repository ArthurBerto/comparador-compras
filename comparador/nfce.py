"""Leitura da NFC-e de MG (página "Consulta Completa" do portal da SEF)."""

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

import pdfplumber
from bs4 import BeautifulSoup
from pdfplumber.utils.exceptions import PdfminerException

COLUNAS_ITENS = [
    "Número",
    "Descrição",
    "Quantidade",
    "Unidade Comercial",
    "Valor Unitário",
    "Valor(R$)",
]


class NotaInvalida(ValueError):
    """O arquivo não pôde ser lido. A mensagem é mostrada ao usuário."""


@dataclass(frozen=True)
class ItemLido:
    descricao: str
    quantidade: Decimal
    unidade: str
    preco_unitario: Decimal
    valor_total: Decimal


@dataclass(frozen=True)
class NotaLida:
    """Dados da nota. O destinatário (nome e CPF) nunca é lido."""

    chave_acesso: str
    cnpj: str
    loja_nome: str
    data_emissao: date
    valor_total: Decimal
    itens: list[ItemLido]


def ler_pdf(conteudo: bytes) -> NotaLida:
    try:
        with pdfplumber.open(BytesIO(conteudo)) as pdf:
            texto = "\n".join(pagina.extract_text() for pagina in pdf.pages)
            tabelas = [
                [[_limpar(celula) for celula in linha] for linha in tabela]
                for pagina in pdf.pages
                for tabela in pagina.extract_tables()
            ]
    except PdfminerException as erro:
        raise NotaInvalida("O arquivo não é um PDF válido.") from erro
    return _montar_nota(texto, tabelas)


def ler_html(conteudo: bytes) -> NotaLida:
    pagina = BeautifulSoup(conteudo, "html.parser")
    # Em telas pequenas, tabelas do PrimeFaces repetem o título dentro da célula.
    for oculto in pagina.select("script, style, .ui-column-title"):
        oculto.decompose()

    tabelas = []
    for tabela in pagina.find_all("table"):
        linhas = [
            [
                _limpar(celula.get_text(" "))
                for celula in linha.find_all(["th", "td"], recursive=False)
            ]
            for linha in tabela.find_all("tr")
            if linha.find_parent("table") is tabela  # ignora tabelas internas
        ]
        linhas = [linha for linha in linhas if linha]
        if linhas:
            tabelas.append(linhas)
    return _montar_nota(pagina.get_text("\n"), tabelas)


def _montar_nota(texto: str, tabelas: list) -> NotaLida:
    if "Chave de acesso" not in texto:
        raise NotaInvalida(
            "Não reconheci uma NFC-e de MG neste arquivo. Abra a Consulta Completa no "
            "Chrome e use Imprimir > Salvar como PDF. Fotos não funcionam."
        )
    if not re.search(r"Situação atual:\s*AUTORIZADA\b", texto):
        raise NotaInvalida("A nota não está com a situação AUTORIZADA.")

    chave = _ler_chave(texto)
    return NotaLida(
        chave_acesso=chave,
        cnpj=chave[6:20],
        loja_nome=_valor(tabelas, "CNPJ", "Nome / Razão Social"),
        data_emissao=_ler_data(_valor(tabelas, "Modelo", "Data Emissão")),
        valor_total=_ler_reais(
            _valor(tabelas, "Valor total do serviço", "Valor total do serviço")
        ),
        itens=_ler_itens(tabelas),
    )


def chave_valida(chave: str) -> bool:
    """Confere o formato e o dígito verificador (módulo 11, pesos de 2 a 9)."""
    if not re.fullmatch(r"[0-9]{6}[0-9A-Z]{12}[0-9]{26}", chave):
        return False
    # ord - 48 vale o próprio dígito nos números e segue a regra oficial nas letras.
    soma = sum(
        (ord(caractere) - 48) * (2 + posicao % 8)
        for posicao, caractere in enumerate(reversed(chave[:-1]))
    )
    digito = 11 - soma % 11
    return int(chave[-1]) == (0 if digito > 9 else digito)


def _limpar(celula: str | None) -> str:
    return " ".join((celula or "").split())


def _valor(tabelas: list, primeira_coluna: str, coluna: str) -> str:
    """Busca um valor na tabela que começa com a coluna indicada."""
    for cabecalho, *linhas in tabelas:
        if cabecalho[0] == primeira_coluna and coluna in cabecalho and linhas:
            valor = linhas[0][cabecalho.index(coluna)]
            if valor:
                return valor
    raise NotaInvalida(f"Não encontrei o campo {coluna} no arquivo.")


def _ler_chave(texto: str) -> str:
    achado = re.search(r"Chave de acesso\s+([0-9A-Z./-]+)", texto)
    chave = re.sub(r"[^0-9A-Z]", "", achado[1]) if achado else ""
    if not chave_valida(chave):
        raise NotaInvalida("A chave de acesso da nota é inválida.")
    return chave


def _ler_data(texto: str) -> date:
    try:
        return datetime.strptime(texto[:10], "%d/%m/%Y").date()
    except ValueError as erro:
        raise NotaInvalida(f"Data de emissão inválida: {texto}") from erro


def _ler_reais(texto: str) -> Decimal:
    """Converte "R$ 1.234,56" em Decimal("1234.56")."""
    if not re.fullmatch(r"R\$ ?(\d+|\d{1,3}(\.\d{3})+),\d+", texto):
        raise NotaInvalida(f"Valor em reais inválido: {texto}")
    return Decimal(texto.removeprefix("R$").replace(".", "").replace(",", "."))


def _ler_quantidade(texto: str) -> Decimal:
    """No portal, a quantidade usa ponto decimal: "0.7900"."""
    if not re.fullmatch(r"\d+\.\d+", texto):
        raise NotaInvalida(f"Quantidade inválida: {texto}")
    return Decimal(texto)


def _ler_itens(tabelas: list) -> list[ItemLido]:
    linhas = []
    dentro = False
    for tabela in tabelas:
        if tabela[0] == COLUNAS_ITENS:
            dentro = True
            linhas += tabela[1:]
        # Continuação em outra página, sem o cabeçalho repetido.
        elif dentro and all(
            len(linha) == len(COLUNAS_ITENS) and linha[0].isdigit() for linha in tabela
        ):
            linhas += tabela

    # Um item perdido na leitura passaria despercebido sem esta conferência.
    if not linhas or [linha[0] for linha in linhas] != [
        str(numero) for numero in range(1, len(linhas) + 1)
    ]:
        raise NotaInvalida("Não consegui ler todos os itens da nota.")

    return [
        ItemLido(
            descricao=descricao,
            quantidade=_ler_quantidade(quantidade),
            unidade=unidade,
            preco_unitario=_ler_reais(preco),
            valor_total=_ler_reais(total),
        )
        for _, descricao, quantidade, unidade, preco, total in linhas
    ]
