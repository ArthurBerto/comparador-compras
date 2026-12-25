"""Tela de importação: enviar o PDF, revisar e salvar."""

from decimal import Decimal

import pandas as pd
import streamlit as st
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from comparador.nfce import ItemLido, NotaInvalida, NotaLida, ler_pdf
from comparador.notas import (
    NotaDuplicada,
    buscar_loja,
    conferir,
    nota_existe,
    salvar_nota,
)

TIPOS_DE_LOJA = {
    "supermercado": "Supermercado",
    "acougue": "Açougue",
    "hortifruti": "Hortifrúti",
    "outro": "Outro",
}


def mostrar(engine: Engine) -> None:
    st.header("Importar nota")
    if mensagem := st.session_state.pop("nota_salva", None):
        st.success(mensagem)

    # Trocar a chave do campo é a forma de esvaziá-lo depois de salvar.
    envio = st.session_state.setdefault("envio", 0)
    arquivo = st.file_uploader(
        "PDF da Consulta Completa da NFC-e", type="pdf", key=f"pdf_{envio}"
    )
    if arquivo is None:
        return

    try:
        nota = ler_pdf(arquivo.getvalue())
    except NotaInvalida as erro:
        st.error(_escapar(str(erro)))
        return

    with Session(engine) as sessao:
        if nota_existe(sessao, nota.chave_acesso):
            st.warning("Esta nota já foi salva.")
            return
        _revisar(sessao, nota)


def _revisar(sessao: Session, nota: NotaLida) -> None:
    st.subheader("Revisar")
    st.write(
        f"**Data:** {nota.data_emissao:%d/%m/%Y} · "
        f"**Total:** {_reais(nota.valor_total)}"
    )

    loja = buscar_loja(sessao, nota.cnpj)
    tipos = list(TIPOS_DE_LOJA)
    loja_nome = st.text_input(
        "Loja",
        loja.nome if loja else nota.loja_nome,
        disabled=loja is not None,
        key=f"loja_{nota.chave_acesso}",
    ).strip()
    loja_tipo = st.selectbox(
        "Tipo de loja",
        tipos,
        index=tipos.index(loja.tipo) if loja else None,
        format_func=TIPOS_DE_LOJA.get,
        placeholder="Escolha o tipo",
        disabled=loja is not None,
        key=f"tipo_{nota.chave_acesso}",
    )

    itens = _editar_itens(nota)

    # Esta página do portal não mostra o desconto; a diferença é uma sugestão.
    soma_original = sum(item.valor_total for item in nota.itens)
    desconto = _decimal(
        st.number_input(
            "Desconto (R\\$)",
            min_value=0.0,
            value=float(max(soma_original - nota.valor_total, Decimal(0))),
            format="%.2f",
            help="Sugerido pela diferença entre a soma dos itens e o total da nota.",
            key=f"desconto_{nota.chave_acesso}",
        ),
        2,
    )

    for aviso in conferir(itens, desconto, nota.valor_total):
        st.warning(_escapar(aviso))

    completo = bool(loja_nome and loja_tipo and itens)
    if not completo:
        st.caption("Para salvar, informe a loja, o tipo e ao menos um item.")
    if st.button("Salvar nota", type="primary", disabled=not completo):
        try:
            salvar_nota(
                sessao,
                nota,
                loja_nome=loja_nome,
                loja_tipo=loja_tipo,
                itens=itens,
                desconto=desconto,
                origem="pdf",
            )
        except NotaDuplicada:
            st.warning("Esta nota já foi salva.")
            return
        st.session_state["nota_salva"] = (
            f"Nota de {_escapar(loja_nome)} salva com {len(itens)} itens."
        )
        st.session_state["envio"] += 1
        st.rerun()


def _editar_itens(nota: NotaLida) -> list[ItemLido]:
    # O editor trabalha com float; _decimal devolve as casas exatas do banco.
    tabela = pd.DataFrame(
        {
            "descricao": [item.descricao for item in nota.itens],
            "quantidade": [float(item.quantidade) for item in nota.itens],
            "unidade": [item.unidade for item in nota.itens],
            "preco_unitario": [float(item.preco_unitario) for item in nota.itens],
            "valor_total": [float(item.valor_total) for item in nota.itens],
        }
    )
    numero = st.column_config.NumberColumn
    editada = st.data_editor(
        tabela,
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        key=f"itens_{nota.chave_acesso}",
        column_config={
            "descricao": st.column_config.TextColumn("Descrição", required=True),
            "quantidade": numero(
                "Quantidade", required=True, min_value=0.0001, format="%.4f"
            ),
            "unidade": st.column_config.TextColumn("Unidade", required=True),
            "preco_unitario": numero(
                "Preço unitário", required=True, min_value=0.0, format="%.2f"
            ),
            "valor_total": numero("Total", required=True, min_value=0.0, format="%.2f"),
        },
    )
    # Uma linha recém-adicionada fica com campos vazios até ser preenchida.
    return [
        ItemLido(
            descricao=linha.descricao,
            quantidade=_decimal(linha.quantidade, 4),
            unidade=linha.unidade,
            preco_unitario=_decimal(linha.preco_unitario, 4),
            valor_total=_decimal(linha.valor_total, 2),
        )
        for linha in editada.dropna().itertuples()
    ]


def _decimal(valor: float, casas: int) -> Decimal:
    return Decimal(f"{valor:.{casas}f}")


def _reais(valor: Decimal) -> str:
    texto = f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))
    return f"R\\$ {texto}"


def _escapar(texto: str) -> str:
    """Evita que o Streamlit interprete $ como fórmula matemática."""
    return texto.replace("$", "\\$")
