"""Padronização: liga as descrições das notas a produtos comparáveis."""

import re
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from comparador.modelos import Apelido, Categoria, Item, Produto

CATEGORIAS = [
    "Bebidas",
    "Carnes",
    "Frios e laticínios",
    "Higiene",
    "Hortifrúti",
    "Limpeza",
    "Mercearia",
    "Padaria",
    "Outros",
]
UNIDADES_BASE = ["kg", "L", "un"]

# Tamanho da embalagem na descrição: "5KG", "900 ML", "12X1L".
EMBALAGEM = re.compile(
    r"\b(?:(\d+)\s?X\s?)?(\d+(?:[.,]\d+)?)\s?(KG|GR?|LT?|ML)\b", re.IGNORECASE
)
MEDIDAS = {
    "KG": ("kg", Decimal(1)),
    "G": ("kg", Decimal("0.001")),
    "GR": ("kg", Decimal("0.001")),
    "L": ("L", Decimal(1)),
    "LT": ("L", Decimal(1)),
    "ML": ("L", Decimal("0.001")),
}


class PadronizacaoInvalida(ValueError):
    """Alguma escolha não pôde ser salva. A mensagem é mostrada ao usuário."""


@dataclass(frozen=True)
class Escolha:
    """Como tratar uma descrição e unidade que aparecem nas notas."""

    descricao: str
    unidade: str
    produto: str
    categoria: str | None
    unidade_base: str
    fator: Decimal


def sugerir(descricao: str, unidade: str) -> Escolha:
    """Sugere nome, unidade-base e fator a partir do texto da nota."""
    achado = EMBALAGEM.search(descricao)
    nome = " ".join(EMBALAGEM.sub(" ", descricao).split()) or descricao

    unidade_base, fator = "un", Decimal(1)
    if unidade in MEDIDAS:  # vendido por peso ou volume
        unidade_base, fator = MEDIDAS[unidade]
    elif achado:
        pacotes, tamanho, medida = achado.groups()
        base, por_medida = MEDIDAS[medida.upper()]
        total = (
            int(pacotes or 1) * Decimal(tamanho.replace(",", ".")) * por_medida
        ).normalize()
        if total > 0:
            unidade_base, fator = base, total

    return Escolha(descricao, unidade, nome.capitalize(), None, unidade_base, fator)


def buscar_produto(sessao: Session, nome: str) -> Produto | None:
    """Ignora maiúsculas, para não criar "Arroz" e "arroz"."""
    return sessao.scalar(
        select(Produto).where(func.lower(Produto.nome_padrao) == func.lower(nome))
    )


def listar_pendentes(sessao: Session) -> list[Escolha]:
    """Sugestões para cada descrição ainda sem produto."""
    consulta = (
        select(Item.descricao_original, Item.unidade)
        .where(Item.apelido_id.is_(None))
        .distinct()
        .order_by(Item.descricao_original, Item.unidade)
    )
    pendentes = []
    for descricao, unidade in sessao.execute(consulta):
        escolha = sugerir(descricao, unidade)
        produto = buscar_produto(sessao, escolha.produto)
        if produto and produto.unidade_base == escolha.unidade_base:
            escolha = Escolha(
                descricao,
                unidade,
                produto.nome_padrao,
                produto.categoria.nome,
                escolha.unidade_base,
                escolha.fator,
            )
        pendentes.append(escolha)
    return pendentes


def padronizar(sessao: Session, escolhas: list[Escolha]) -> None:
    """Salva as escolhas e aplica aos itens existentes. Grava todas ou nenhuma."""
    try:
        for escolha in escolhas:
            _padronizar_uma(sessao, escolha)
        sessao.commit()
    except Exception:
        sessao.rollback()
        raise


def _padronizar_uma(sessao: Session, escolha: Escolha) -> None:
    nome = " ".join(escolha.produto.split())
    if not nome:
        raise PadronizacaoInvalida(f"{escolha.descricao}: informe o produto.")

    produto = buscar_produto(sessao, nome)
    if produto is None:
        categoria = sessao.scalar(
            select(Categoria).where(Categoria.nome == escolha.categoria)
        ) or Categoria(nome=escolha.categoria)
        produto = Produto(
            nome_padrao=nome, categoria=categoria, unidade_base=escolha.unidade_base
        )
    # Misturar kg com unidades no mesmo produto tornaria a comparação errada.
    elif (produto.unidade_base, produto.categoria.nome) != (
        escolha.unidade_base,
        escolha.categoria,
    ):
        raise PadronizacaoInvalida(
            f"{escolha.descricao}: o produto {produto.nome_padrao} já existe em "
            f"{produto.categoria.nome}, medido em {produto.unidade_base}. "
            "Use os mesmos valores ou outro nome."
        )

    apelido = Apelido(
        descricao_original=escolha.descricao,
        unidade=escolha.unidade,
        produto=produto,
        fator_conversao=escolha.fator,
    )
    sessao.add(apelido)
    sessao.flush()
    sessao.execute(
        update(Item)
        .where(
            Item.descricao_original == escolha.descricao,
            Item.unidade == escolha.unidade,
        )
        .values(apelido_id=apelido.id)
    )


def listar_apelidos(sessao: Session) -> list[Apelido]:
    return list(
        sessao.scalars(
            select(Apelido)
            .join(Apelido.produto)
            .order_by(Produto.nome_padrao, Apelido.descricao_original)
        )
    )


def desfazer(sessao: Session, apelido: Apelido) -> None:
    """Remove o apelido; os itens voltam a ficar pendentes."""
    produto = apelido.produto
    sessao.delete(apelido)
    sessao.flush()
    # Um produto sem apelidos não tem itens e só ocuparia o nome.
    if not sessao.scalar(select(Apelido.id).where(Apelido.produto == produto).limit(1)):
        sessao.delete(produto)
    sessao.commit()
