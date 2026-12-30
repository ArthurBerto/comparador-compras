"""Códigos de barras: qual linha das notas corresponde a cada produto da prateleira."""

import json
import re
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from comparador.modelos import CodigoDeBarras, Item, Produto
from comparador.produtos import arrumar_marca

# Consulta gratuita e sem chave. "all" inclui limpeza e higiene, e não só alimentos.
ENDERECO = "https://world.openfoodfacts.org/api/v3/product/{}?" + urlencode(
    {
        "product_type": "all",
        "fields": "product_name,product_name_pt,brands,quantity",
    }
)
# O serviço pede que o app se identifique. Sem e-mail nem nada pessoal.
IDENTIFICACAO = "ComparadorDeCompras/1.0"
ESPERA = 6  # segundos: no mercado, é melhor escolher na lista do que esperar
MAIOR_RESPOSTA = 100_000  # bytes


class CodigoInvalido(ValueError):
    """O código não pode ser usado. A mensagem é mostrada ao usuário."""


class ConsultaIndisponivel(Exception):
    """O serviço consultado não respondeu como esperado."""


@dataclass(frozen=True)
class ProdutoConsultado:
    nome: str
    marca: str
    tamanho: str


def ler_codigo(texto: str) -> str:
    """Confere o código e o devolve com 8 ou 13 números. Igual a codigo.js."""
    codigo = re.sub(r"[\s.-]", "", texto)
    if re.fullmatch(r"[0-9]{12}", codigo):
        codigo = "0" + codigo  # UPC, dos Estados Unidos: é um EAN-13 com zero antes
    if not re.fullmatch(r"[0-9]{8}|[0-9]{13}", codigo) or not _digito_confere(codigo):
        raise CodigoInvalido("Código de barras inválido. Confira os números.")
    if codigo[0] == "2":
        raise CodigoInvalido(
            "Esta etiqueta é da própria loja e muda a cada pesagem. Use a busca."
        )
    return codigo


def _digito_confere(codigo: str) -> bool:
    """Da direita para a esquerda, os pesos são 1 e 3, e a soma é múltipla de 10."""
    return (
        sum(int(n) * (3 if i % 2 else 1) for i, n in enumerate(reversed(codigo))) % 10
        == 0
    )


def listar_codigos(sessao: Session) -> dict[str, list]:
    """O que cada código é: a linha da nota ou, se nunca foi comprado, o produto exato.

    {"7890000000000": ["ARROZ 5KG", "UN"], "7890000000017": ["12", "Prato Fino", 2.0]}
    """
    return {
        ligacao.codigo: [ligacao.descricao_original, ligacao.unidade]
        if ligacao.produto_id is None
        else [str(ligacao.produto_id), ligacao.marca, float(ligacao.tamanho)]
        for ligacao in sessao.scalars(select(CodigoDeBarras))
    }


def ligar_codigo(sessao: Session, codigo: str, descricao: str, unidade: str) -> None:
    """Liga o código a uma linha já comprada. Ligar de novo corrige a escolha."""
    codigo = ler_codigo(codigo)
    comprada = select(Item.id).where(
        Item.descricao_original == descricao, Item.unidade == unidade
    )
    if sessao.scalar(comprada.limit(1)) is None:
        raise CodigoInvalido("Este item não está mais nas suas notas.")
    _salvar(sessao, codigo, descricao_original=descricao, unidade=unidade)


def ligar_ao_tipo(
    sessao: Session, codigo: str, produto_id: int, marca: str, tamanho: Decimal
) -> None:
    """Liga um código nunca comprado a um produto que já está nas notas."""
    codigo = ler_codigo(codigo)
    marca_certa = arrumar_marca(sessao, marca)
    if not marca_certa:
        raise CodigoInvalido("Informe a marca.")
    if sessao.get(Produto, produto_id) is None:
        raise CodigoInvalido("Este tipo de produto não existe mais.")
    _salvar(
        sessao,
        codigo,
        produto_id=produto_id,
        marca=marca_certa,
        tamanho=tamanho,
    )


def _salvar(sessao: Session, codigo: str, **escolha) -> None:
    # O que não foi escolhido volta a ser vazio: cada código tem uma forma só.
    colunas = ("descricao_original", "unidade", "produto_id", "marca", "tamanho")
    campos = {coluna: escolha.get(coluna) for coluna in colunas}
    sessao.execute(
        insert(CodigoDeBarras)
        .values(codigo=codigo, **campos)
        .on_conflict_do_update(index_elements=["codigo"], set_=campos)
    )
    sessao.commit()


@lru_cache(maxsize=500)
def consultar(codigo: str) -> ProdutoConsultado | None:
    """Busca o produto no Open Food Facts. Nada pessoal é enviado."""
    resposta = baixar(ENDERECO.format(ler_codigo(codigo)), MAIOR_RESPOSTA)
    if resposta is None:
        return None
    try:
        produto = json.loads(resposta).get("product") or {}
        # Os dados vêm de voluntários: qualquer campo pode faltar.
        achado = ProdutoConsultado(
            nome=limpar_texto(produto.get("product_name_pt"))
            or limpar_texto(produto.get("product_name")),
            marca=limpar_texto(produto.get("brands")),
            tamanho=limpar_texto(produto.get("quantity")),
        )
    except (ValueError, AttributeError):  # resposta estranha
        raise ConsultaIndisponivel from None
    return achado if achado.nome or achado.marca else None


def baixar(endereco: str, limite: int, chave: str = "") -> bytes | None:
    """O conteúdo, ou None se o endereço não existir."""
    pedido = Request(endereco, headers={"User-Agent": IDENTIFICACAO})
    if chave:  # não segue para outro endereço em um desvio
        pedido.add_unredirected_header("Authorization", f"Bearer {chave}")
        pedido.add_header("Accept", "application/json")
    try:
        with urlopen(pedido, timeout=ESPERA) as resposta:
            return resposta.read(limite)
    except HTTPError as erro:
        if erro.code == 404:
            return None
        raise ConsultaIndisponivel from None
    except OSError:  # sem conexão
        raise ConsultaIndisponivel from None


def limpar_texto(valor: object) -> str:
    if isinstance(valor, list):
        valor = ", ".join(str(parte) for parte in valor)
    return " ".join(valor.split())[:120] if isinstance(valor, str) else ""
