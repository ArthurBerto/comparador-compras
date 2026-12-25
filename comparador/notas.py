"""Conferência e gravação de notas."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from comparador.modelos import Apelido, Item, Loja, Nota
from comparador.nfce import ItemLido, NotaLida

TOLERANCIA = Decimal("0.01")  # lojas podem arredondar ou truncar os centavos


class NotaDuplicada(Exception):
    """A chave de acesso já está no banco."""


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


def buscar_loja(sessao: Session, cnpj: str) -> Loja | None:
    return sessao.scalar(select(Loja).where(Loja.cnpj == cnpj))


def nota_existe(sessao: Session, chave_acesso: str) -> bool:
    consulta = select(Nota.id).where(Nota.chave_acesso == chave_acesso)
    return sessao.scalar(consulta) is not None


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

    Uma loja já cadastrada não é alterada.
    """
    loja = buscar_loja(sessao, nota.cnpj) or Loja(
        cnpj=nota.cnpj, nome=loja_nome, tipo=loja_tipo
    )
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
    # Descrições já conhecidas são reconhecidas sozinhas.
    descricoes = [linha.descricao_original for linha in linhas]
    conhecidos = {
        (apelido.descricao_original, apelido.unidade): apelido.id
        for apelido in sessao.scalars(
            select(Apelido).where(Apelido.descricao_original.in_(descricoes))
        )
    }
    for linha in linhas:
        linha.apelido_id = conhecidos.get((linha.descricao_original, linha.unidade))
    pendentes = sum(linha.apelido_id is None for linha in linhas)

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
            raise NotaDuplicada from erro
        raise
    return pendentes


def listar_notas(sessao: Session) -> list[Nota]:
    return list(
        sessao.scalars(select(Nota).order_by(Nota.data_emissao.desc(), Nota.id.desc()))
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
