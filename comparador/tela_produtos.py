"""Tela de produtos: dar nome, categoria e unidade comparável aos itens."""

import pandas as pd
import streamlit as st
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from comparador.formato import decimal, escapar
from comparador.modelos import Apelido
from comparador.produtos import (
    CATEGORIAS,
    UNIDADES_BASE,
    Escolha,
    PadronizacaoInvalida,
    desfazer,
    listar_apelidos,
    listar_pendentes,
    padronizar,
)


def mostrar(engine: Engine) -> None:
    st.header("Padronizar produtos")
    if mensagem := st.session_state.pop("produtos_salvos", None):
        st.success(mensagem)
    with Session(engine) as sessao:
        _mostrar_pendentes(sessao)
        _mostrar_padronizados(sessao)


def _mostrar_pendentes(sessao: Session) -> None:
    pendentes = listar_pendentes(sessao)
    if not pendentes:
        st.write("Nenhum item pendente.")
        return

    st.write(
        "Confira as sugestões e escolha a categoria. "
        "**Só as linhas com categoria são salvas.**"
    )
    st.caption(
        "Use o mesmo nome de produto para itens que você quer comparar entre si. "
        "O fator é quanto cada unidade vendida contém: um pacote de 5 kg tem fator 5."
    )
    # As edições ficam presas à posição da linha; a chave muda quando a lista muda.
    chave = "|".join(f"{p.descricao}/{p.unidade}" for p in pendentes)
    editada = st.data_editor(
        pd.DataFrame(
            {
                "descricao": [p.descricao for p in pendentes],
                "unidade": [p.unidade for p in pendentes],
                "produto": [p.produto for p in pendentes],
                "categoria": pd.Series([p.categoria for p in pendentes], dtype="str"),
                "unidade_base": [p.unidade_base for p in pendentes],
                "fator": [float(p.fator) for p in pendentes],
            }
        ),
        hide_index=True,
        width="stretch",
        disabled=["descricao", "unidade"],
        key=f"pendentes_{hash(chave)}",
        column_config={
            "descricao": "Na nota",
            "unidade": "Unidade",
            "produto": st.column_config.TextColumn("Produto", required=True),
            "categoria": st.column_config.SelectboxColumn(
                "Categoria", options=CATEGORIAS
            ),
            "unidade_base": st.column_config.SelectboxColumn(
                "Comparar por", options=UNIDADES_BASE, required=True
            ),
            "fator": st.column_config.NumberColumn(
                "Fator", required=True, min_value=0.000001, format="%.6g"
            ),
        },
    )
    escolhas = [
        Escolha(
            descricao=linha.descricao,
            unidade=linha.unidade,
            produto=linha.produto,
            categoria=linha.categoria,
            unidade_base=linha.unidade_base,
            fator=decimal(linha.fator, 6),
        )
        for linha in editada.dropna(subset=["categoria"]).itertuples()
    ]
    if st.button("Salvar produtos", type="primary", disabled=not escolhas):
        try:
            padronizar(sessao, escolhas)
        except PadronizacaoInvalida as erro:
            st.error(escapar(str(erro)))
            return
        st.session_state["produtos_salvos"] = f"Padronizados: {len(escolhas)}."
        st.rerun()


def _mostrar_padronizados(sessao: Session) -> None:
    apelidos = listar_apelidos(sessao)
    if not apelidos:
        return

    st.subheader("Já padronizados")
    st.dataframe(
        [
            {
                "Produto": apelido.produto.nome_padrao,
                "Categoria": apelido.produto.categoria.nome,
                "Na nota": apelido.descricao_original,
                "Unidade": apelido.unidade,
                "Comparar por": apelido.produto.unidade_base,
                "Fator": float(apelido.fator_conversao),
            }
            for apelido in apelidos
        ],
        hide_index=True,
        width="stretch",
    )
    por_id = {apelido.id: apelido for apelido in apelidos}
    escolhido = st.selectbox(
        "Corrigir uma padronização",
        list(por_id),
        index=None,
        format_func=lambda id_: _nome_do_apelido(por_id[id_]),
        placeholder="Escolha para desfazer",
    )
    if escolhido and st.button("Desfazer e voltar para pendentes"):
        desfazer(sessao, por_id[escolhido])
        st.rerun()


def _nome_do_apelido(apelido: Apelido) -> str:
    return (
        f"{apelido.descricao_original} ({apelido.unidade}) → "
        f"{apelido.produto.nome_padrao}"
    )
