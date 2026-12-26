"""Leitura da NFC-e de MG, nas duas páginas do portal da SEF.

- Consulta Completa: tem todos os campos e é a usada nos PDFs.
- Resumo: a página que abre pelo QR Code, logo depois do captcha.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

from bs4 import BeautifulSoup

COLUNAS_ITENS = [
    "Número",
    "Descrição",
    "Quantidade",
    "Unidade Comercial",
    "Valor Unitário",
    "Valor(R$)",
]


# Os espaços podem ser quebras de linha: a página chega como tabela ou como texto.
ITEM_DO_RESUMO = re.compile(
    r"(?P<descricao>\S[^\n]*?)\s*\(\s*Código:\s*\w*\s*\)\s*"
    r"Qtde total de [íi]tens:\s*(?P<quantidade>[\d.]+)\s+"
    r"UN:\s*(?P<unidade>\S+)\s+"
    r"Valor total R\$:\s*(?P<total>R\$\s*[\d.,]+)"
)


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

    chave_acesso: str | None  # só uma nota digitada pode não ter chave nem CNPJ
    cnpj: str | None
    loja_nome: str
    data_emissao: date
    valor_total: Decimal
    itens: list[ItemLido]


def ler_arquivo(conteudo: bytes | str) -> tuple[NotaLida, str]:
    """Lê um PDF ou HTML, reconhecido pelo conteúdo, e devolve também a origem."""
    if isinstance(conteudo, bytes) and conteudo.lstrip().startswith(b"%PDF"):
        return ler_pdf(conteudo), "pdf"
    return ler_html(conteudo), "html"


def ler_pdf(conteudo: bytes) -> NotaLida:
    # Importada só aqui porque é pesada: assim não atrasa a abertura da busca.
    import pdfplumber
    from pdfplumber.utils.exceptions import PdfminerException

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


def ler_html(conteudo: bytes | str) -> NotaLida:
    """Aceita também o texto puro do resumo, sem as marcações da página."""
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
    texto = pagina.get_text("\n")
    completa = any(tabela[0] == COLUNAS_ITENS for tabela in tabelas)
    itens = [] if completa else _ler_itens_do_resumo(texto, tabelas)
    if not itens:
        return _montar_nota(texto, tabelas)
    # A chave pode estar só em um campo ou link, e não no texto visível.
    atributos = " | ".join(
        str(tag[nome])
        for nome in ("value", "href")
        for tag in pagina.find_all(attrs={nome: True})
    )
    return _montar_resumo(texto, tabelas, itens, atributos)


def _ler_itens_do_resumo(texto: str, tabelas: list) -> list[ItemLido]:
    """Cada linha traz: descrição, "Qtde total de ítens: 1.000", "UN: PT" e o total."""
    linhas = (" ".join(linha) for tabela in tabelas for linha in tabela)
    achados = [
        achado for linha in linhas if (achado := ITEM_DO_RESUMO.fullmatch(linha))
    ]
    itens = []
    for achado in achados or ITEM_DO_RESUMO.finditer(texto):
        quantidade = _ler_quantidade(achado["quantidade"])
        total = _ler_reais(_limpar(achado["total"]))
        if not quantidade:
            raise NotaInvalida(f"Quantidade inválida em {achado['descricao']}.")
        itens.append(
            ItemLido(
                descricao=achado["descricao"],
                quantidade=quantidade,
                unidade=achado["unidade"],
                # O resumo não mostra o preço unitário.
                preco_unitario=(total / quantidade).quantize(Decimal("0.0001")),
                valor_total=total,
            )
        )
    return itens


def _montar_resumo(
    texto: str, tabelas: list, itens: list[ItemLido], atributos: str
) -> NotaLida:
    linhas, texto = texto, _limpar(texto)
    if re.search(r"\bCANCELADA\b", texto, re.IGNORECASE):
        raise NotaInvalida("A nota está cancelada.")

    rodape = re.search(r"tens:? (\d+) Valor total R\$:? ([\d.,]+)", texto)
    if not rodape or int(rodape[1]) != len(itens):
        raise NotaInvalida("Não consegui ler todos os itens da nota.")
    total = _ler_total(rodape[2])
    desconto = re.search(r"\bDescontos?(?: R\$)?:? ([\d.,]+)", texto, re.IGNORECASE)
    # Se o total é a soma dos itens, o desconto ainda não foi abatido.
    if desconto and total == sum(item.valor_total for item in itens):
        total -= _ler_total(desconto[1])

    chave = _achar_chave(texto, atributos)
    return NotaLida(
        chave_acesso=chave,
        cnpj=chave[6:20],
        loja_nome=_achar_loja(linhas, tabelas, chave[6:20]),
        data_emissao=_achar_data(texto, chave),
        valor_total=total,
        itens=itens,
    )


def _ler_total(texto: str) -> Decimal:
    """No rodapé do resumo, o total usa ponto decimal: "1024.00"."""
    if re.fullmatch(r"\d+\.\d{2}", texto):
        return Decimal(texto)
    return _ler_reais(f"R$ {texto}")


def _achar_chave(texto: str, atributos: str = "") -> str:
    """Acha a chave em qualquer lugar da página, conferindo o dígito verificador."""
    # O Safari transforma números em links de telefone e parte a chave em pedaços, então
    # aceita vários separadores seguidos. O "(?=" testa cada posição do texto, mesmo que
    # um número qualquer venha logo antes da chave.
    formato = r"(?<!\d)(?=(\d(?:[\W_]{0,6}[0-9A-Z]){43})(?![0-9A-Z]))"
    for candidata in re.findall(formato, texto) + re.findall(formato, atributos):
        chave = re.sub(r"[\W_]", "", candidata)
        # 31 é Minas Gerais e 65 é NFC-e: evita juntar números que não são a chave.
        if chave[:2] == "31" and chave[20:22] == "65" and chave_valida(chave):
            return chave

    # Mostra só o formato, sem revelar letras nem números da nota.
    trecho = texto.partition("Chave de acesso")[2][:70]
    trecho = re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "0", trecho))
    raise NotaInvalida(
        "Não encontrei a chave de acesso. Na página da nota, toque em Chave de acesso "
        f"para abrir e envie de novo. Formato encontrado: {trecho.strip() or 'nenhum'}"
    )


def _achar_data(texto: str, chave: str) -> date:
    """Usa a data que combina com o ano e o mês gravados na chave de acesso.

    Pode haver mais de uma, como emissão e autorização: a emissão é a primeira.
    """
    achadas = re.findall(r"\b\d{2} ?/ ?\d{2} ?/ ?\d{4}\b", texto)
    datas = {_ler_data(achada.replace(" ", "")) for achada in achadas}
    do_mes = [data for data in datas if f"{data:%y%m}" == chave[2:6]]
    if not do_mes:
        raise NotaInvalida("Não encontrei a data de emissão nesta página.")
    return min(do_mes)


def _achar_loja(texto: str, tabelas: list, cnpj: str) -> str:
    try:
        return _valor(tabelas, "CNPJ", "Nome / Razão Social")
    except NotaInvalida:
        pass
    # No topo do resumo, o nome vem logo antes do CNPJ. Conferir o número evita
    # confundir a loja com o destinatário, que nunca é lido.
    linhas = [_limpar(linha) for linha in texto.splitlines() if linha.strip()]
    for i, linha in enumerate(linhas):
        antes, _, depois = " ".join(linhas[i : i + 2]).partition("CNPJ")
        if "CNPJ" in linha and re.sub(r"[^0-9A-Z]", "", depois).startswith(cnpj):
            nome = antes.strip() or (linhas[i - 1] if i else "")
            if nome:
                return nome
    return f"CNPJ {cnpj}"  # dá para corrigir o nome depois de salvar


def _montar_nota(texto: str, tabelas: list) -> NotaLida:
    if "Chave de acesso" not in texto:
        raise NotaInvalida(
            "Não reconheci uma NFC-e de MG. Abra a nota no portal da SEF-MG, espere a "
            "lista de itens aparecer e envie de novo. Fotos não funcionam."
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
