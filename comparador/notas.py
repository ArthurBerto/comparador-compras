"""Conferência e gravação de notas."""

from dataclasses import replace
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from comparador.formato import normalizar
from comparador.modelos import Apelido, Item, Loja, Nota
from comparador.nfce import ItemLido, NotaLida

TIPOS_DE_LOJA = {
    "supermercado": "Supermercado",
    "acougue": "Açougue",
    "hortifruti": "Hortifrúti",
    "outro": "Outro",
}
# Trechos do nome que indicam o tipo. A ordem importa: "Mercado das Carnes" é açougue.
PISTAS_DO_TIPO = {
    "acougue": ("acougue", "carnes", "frigorifico"),
    "hortifruti": ("hortifrut", "sacolao", "verdura", "frutas"),
    "supermercado": ("mercado", "mercad", "mercearia", "atacad", "atacarejo"),
}
TOLERANCIA = Decimal("0.01")  # lojas podem arredondar ou truncar os centavos


class NotaDuplicada(Exception):
    """A nota já está no banco."""

    def __init__(self, nota: Nota):
        super().__init__(nota.id)
        self.nota = nota


def conferir(
    itens: list[ItemLido], desconto: Decimal, valor_total: Decimal
) -> list[str]:
    """Aponta diferenças de valor que merecem atenção antes de salvar."""
    avisos = [
        f"{item.descricao}: quantidade × preço não bate com o total do item."
        for item in itens
        if abs(item.quantidade * item.preco_unitario - item.valor_total) > TOLERANCIA
    ]
    diferenca = sum(item.valor_total for item in itens) - desconto - valor_total
    if diferenca:
        avisos.append(
            "A soma dos itens menos o desconto difere do total da nota em "
            f"{abs(diferenca):.2f}".replace(".", ",")
            + "."
        )
    return avisos


def abater_desconto(
    itens: list[ItemLido], desconto: Decimal, valor_total: Decimal
) -> Decimal:
    """O total pago. No cupom, "Valor total" é a soma dos itens, antes do desconto."""
    soma = sum(item.valor_total for item in itens)
    return soma - desconto if valor_total == soma > desconto else valor_total


def buscar_loja(sessao: Session, cnpj: str | None, nome: str) -> Loja | None:
    """Procura pelo CNPJ e, se um dos lados não o tiver, pelo nome."""
    if cnpj:
        loja = sessao.scalar(select(Loja).where(Loja.cnpj == cnpj))
        if loja:
            return loja
    lojas = sessao.scalars(select(Loja).order_by(Loja.id))
    return next(
        (
            loja
            for loja in lojas
            if not (cnpj and loja.cnpj) and normalizar(loja.nome) == normalizar(nome)
        ),
        None,
    )


def buscar_repetida(sessao: Session, nota: NotaLida, loja: Loja | None) -> Nota | None:
    """A mesma chave ou, se uma das duas não tem chave, a mesma compra."""
    if nota.chave_acesso:
        repetida = sessao.scalar(
            select(Nota).where(Nota.chave_acesso == nota.chave_acesso)
        )
        if repetida:
            return repetida
    if loja is None:
        return None
    mesma_compra = select(Nota).where(
        Nota.loja == loja,
        Nota.data_emissao == nota.data_emissao,
        Nota.valor_total == nota.valor_total,
    )
    if nota.chave_acesso:
        mesma_compra = mesma_compra.where(Nota.chave_acesso.is_(None))
    return sessao.scalar(mesma_compra.limit(1))


def sugerir_tipo(loja_nome: str) -> str:
    nome = normalizar(loja_nome)
    for tipo, pistas in PISTAS_DO_TIPO.items():
        if any(pista in nome for pista in pistas):
            return tipo
    return "outro"


def sugerir_desconto(nota: NotaLida) -> Decimal:
    """A página do portal não mostra o desconto; a diferença é uma sugestão."""
    soma = sum(item.valor_total for item in nota.itens)
    return max(soma - nota.valor_total, Decimal(0))


def importar_nota(sessao: Session, nota: NotaLida, origem: str) -> int:
    """Salva a nota como foi lida, com o tipo da loja e o desconto sugeridos.

    A revisão é feita depois, na nota salva. Devolve quantos itens faltam padronizar.
    """
    return salvar_nota(
        sessao,
        nota,
        loja_nome=nota.loja_nome,
        loja_tipo=sugerir_tipo(nota.loja_nome),
        itens=nota.itens,
        desconto=sugerir_desconto(nota),
        origem=origem,
    )


def salvar_nota(
    sessao: Session,
    nota: NotaLida,
    *,
    loja_nome: str,
    loja_tipo: str,
    itens: list[ItemLido],
    desconto: Decimal,
    origem: str,
) -> int:
    """Grava a nota inteira ou nada e devolve quantos itens faltam padronizar.

    Uma loja já cadastrada só ganha o CNPJ, se ainda não o tinha.
    """
    loja = buscar_loja(sessao, nota.cnpj, loja_nome)
    if repetida := buscar_repetida(sessao, nota, loja):
        raise NotaDuplicada(repetida)
    loja = loja or Loja(nome=loja_nome, tipo=loja_tipo)
    loja.cnpj = loja.cnpj or nota.cnpj
    linhas = [
        Item(
            descricao_original=item.descricao.strip(),
            quantidade=item.quantidade,
            unidade=item.unidade.strip().upper(),
            preco_unitario=item.preco_unitario,
            valor_total=item.valor_total,
        )
        for item in itens
    ]
    pendentes = _ligar_apelidos(sessao, linhas)

    sessao.add(
        Nota(
            chave_acesso=nota.chave_acesso,
            loja=loja,
            data_emissao=nota.data_emissao,
            desconto=desconto,
            valor_total=nota.valor_total,
            origem=origem,
            itens=linhas,
        )
    )
    try:
        sessao.commit()
    except IntegrityError as erro:
        sessao.rollback()
        if erro.orig.diag.constraint_name == "uq_notas_chave_acesso":
            # Dois envios da mesma nota ao mesmo tempo.
            raise NotaDuplicada(buscar_repetida(sessao, nota, None)) from erro
        raise
    return pendentes


def listar_descricoes(sessao: Session) -> dict[str, str]:
    """Descrições já compradas e a unidade mais recente de cada uma."""
    consulta = select(Item.descricao_original, Item.unidade).order_by(Item.id)
    return dict(sorted(dict(sessao.execute(consulta).all()).items()))


def usar_descricoes_conhecidas(
    sessao: Session, itens: list[ItemLido]
) -> list[ItemLido]:
    """Troca "Limão Tahiti" por "LIMAO TAHITI", se a nota de outra compra diz assim."""
    conhecidas = {normalizar(nome): nome for nome in listar_descricoes(sessao)}
    return [
        replace(
            item,
            descricao=conhecidas.get(
                normalizar(item.descricao), " ".join(item.descricao.upper().split())
            ),
        )
        for item in itens
    ]


def _ligar_apelidos(sessao: Session, linhas: list[Item]) -> int:
    """Reconhece as descrições já padronizadas e conta as que faltam."""
    descricoes = [linha.descricao_original for linha in linhas]
    conhecidos = {
        (apelido.descricao_original, apelido.unidade): apelido.id
        for apelido in sessao.scalars(
            select(Apelido).where(Apelido.descricao_original.in_(descricoes))
        )
    }
    for linha in linhas:
        linha.apelido_id = conhecidos.get((linha.descricao_original, linha.unidade))
    return sum(linha.apelido_id is None for linha in linhas)


def editar_nota(
    sessao: Session,
    nota: Nota,
    *,
    loja_nome: str,
    loja_tipo: str,
    itens: list[ItemLido],
    desconto: Decimal,
) -> None:
    """Corrige uma nota salva. A loja é corrigida em todas as notas dela."""
    nota.loja.nome, nota.loja.tipo = loja_nome, loja_tipo
    nota.desconto = desconto
    if nota.origem == "digitada":
        nota.valor_total = abater_desconto(itens, desconto, nota.valor_total)
    for linha, item in zip(nota.itens, itens, strict=True):
        linha.descricao_original = item.descricao.strip()
        linha.quantidade = item.quantidade
        linha.unidade = item.unidade.strip().upper()
        linha.preco_unitario = item.preco_unitario
        linha.valor_total = item.valor_total
    _ligar_apelidos(sessao, nota.itens)
    sessao.commit()


def conferir_salva(nota: Nota) -> list[str]:
    """Os mesmos avisos da importação, para uma nota já salva."""
    itens = [
        ItemLido(
            linha.descricao_original,
            linha.quantidade,
            linha.unidade,
            linha.preco_unitario,
            linha.valor_total,
        )
        for linha in nota.itens
    ]
    return conferir(itens, nota.desconto, nota.valor_total)


def listar_notas(sessao: Session) -> list[Nota]:
    """Traz lojas e itens junto, para não consultar o banco uma vez por nota."""
    return list(
        sessao.scalars(
            select(Nota)
            .options(joinedload(Nota.loja), selectinload(Nota.itens))
            .order_by(Nota.data_emissao.desc(), Nota.id.desc())
        )
    )


def excluir_nota(sessao: Session, nota: Nota) -> None:
    """Exclui a nota e seus itens. Os apelidos continuam valendo."""
    loja = nota.loja
    sessao.delete(nota)
    sessao.flush()
    # Sem outras notas, a loja sai junto: ao reimportar, dá para corrigir o tipo.
    if not sessao.scalar(select(Nota.id).where(Nota.loja == loja).limit(1)):
        sessao.delete(loja)
    sessao.commit()
