"""Códigos de barras: qual linha das notas corresponde a cada produto da prateleira."""

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from comparador.modelos import CodigoDeBarras, Item

# Consulta gratuita e sem chave. "all" inclui limpeza e higiene, e não só alimentos.
ENDERECO = "https://world.openfoodfacts.org/api/v3/product/{}?" + urlencode(
    {
        "product_type": "all",
        "fields": "product_name,product_name_pt,brands,quantity,"
        "selected_images,image_front_small_url",
    }
)
# Só baixa fotos do próprio serviço e dos irmãos dele (higiene, limpeza e animais).
ENDERECO_DE_FOTO = re.compile(
    r"https://images\.open(food|beauty|products|petfood)facts\.org/[\w./-]+\.jpg"
)
# O serviço pede que o app se identifique. Sem e-mail nem nada pessoal.
IDENTIFICACAO = "ComparadorDeCompras/1.0"
ESPERA = 6  # segundos: no mercado, é melhor escolher na lista do que esperar
MAIOR_RESPOSTA = 100_000  # bytes
MAIOR_FOTO = 300_000  # bytes; a versão pequena costuma ter cerca de 10 mil


class CodigoInvalido(ValueError):
    """O código não pode ser usado. A mensagem é mostrada ao usuário."""


class ConsultaIndisponivel(Exception):
    """O Open Food Facts não respondeu como esperado."""


@dataclass(frozen=True)
class ProdutoConsultado:
    nome: str
    marca: str
    tamanho: str
    foto: str = ""  # endereço da foto da frente, em tamanho pequeno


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


def listar_codigos(sessao: Session) -> dict[str, list[str]]:
    """{"7890000000000": ["ARROZ 5KG", "UN"]}"""
    return {
        ligacao.codigo: [ligacao.descricao_original, ligacao.unidade]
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
    escolha = {"descricao_original": descricao, "unidade": unidade}
    sessao.execute(
        insert(CodigoDeBarras)
        .values(codigo=codigo, **escolha)
        .on_conflict_do_update(index_elements=["codigo"], set_=escolha)
    )
    sessao.commit()


@lru_cache(maxsize=500)  # o nome e a foto do mesmo código gastam uma consulta só
def consultar(codigo: str) -> ProdutoConsultado | None:
    """Busca o produto no Open Food Facts. Nada pessoal é enviado."""
    resposta = _baixar(ENDERECO.format(ler_codigo(codigo)), MAIOR_RESPOSTA)
    if resposta is None:
        return None
    try:
        produto = json.loads(resposta).get("product") or {}
        # Os dados vêm de voluntários: qualquer campo pode faltar.
        achado = ProdutoConsultado(
            nome=_texto(produto.get("product_name_pt"))
            or _texto(produto.get("product_name")),
            marca=_texto(produto.get("brands")),
            tamanho=_texto(produto.get("quantity")),
            foto=_escolher_foto(produto),
        )
    except (ValueError, AttributeError):  # resposta estranha
        raise ConsultaIndisponivel from None
    return achado if achado.nome or achado.marca or achado.foto else None


def baixar_foto(codigo: str) -> bytes | None:
    """A foto da frente da embalagem, em JPEG, ou None se não houver."""
    produto = consultar(codigo)
    if not produto or not produto.foto:
        return None
    foto = _baixar(produto.foto, MAIOR_FOTO + 1)
    if foto is None or len(foto) > MAIOR_FOTO or not foto.startswith(b"\xff\xd8\xff"):
        return None
    return foto


def _baixar(endereco: str, limite: int) -> bytes | None:
    """O conteúdo, ou None se o endereço não existir."""
    pedido = Request(endereco, headers={"User-Agent": IDENTIFICACAO})
    try:
        with urlopen(pedido, timeout=ESPERA) as resposta:
            return resposta.read(limite)
    except HTTPError as erro:
        if erro.code == 404:
            return None
        raise ConsultaIndisponivel from None
    except OSError:  # sem conexão
        raise ConsultaIndisponivel from None


def _escolher_foto(produto: dict) -> str:
    """De preferência a da embalagem em português; senão, a principal."""
    try:
        em_portugues = produto["selected_images"]["front"]["small"]["pt"]
    except (KeyError, TypeError):
        em_portugues = None
    for endereco in (em_portugues, produto.get("image_front_small_url")):
        if isinstance(endereco, str) and ENDERECO_DE_FOTO.fullmatch(endereco):
            return endereco
    return ""


def _texto(valor: object) -> str:
    if isinstance(valor, list):
        valor = ", ".join(str(parte) for parte in valor)
    return " ".join(valor.split())[:120] if isinstance(valor, str) else ""
