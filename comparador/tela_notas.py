"""Tela de notas salvas, com exclusão."""

import streamlit as st
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from comparador.formato import escapar, reais
from comparador.modelos import Nota
from comparador.notas import excluir_nota, listar_notas


def mostrar(engine: Engine) -> None:
    st.header("Notas salvas")
    with Session(engine) as sessao:
        notas = listar_notas(sessao)
        if not notas:
            st.write("Nenhuma nota salva.")
            return

        st.dataframe(
            [
                {
                    "Data": nota.data_emissao,
                    "Loja": nota.loja.nome,
                    "Itens": len(nota.itens),
                    "Total": float(nota.valor_total),
                }
                for nota in notas
            ],
            hide_index=True,
            width="stretch",
            column_config={
                "Data": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "Total": st.column_config.NumberColumn(format="R$ %.2f"),
            },
        )

        por_id = {nota.id: nota for nota in notas}
        escolhida = st.selectbox(
            "Excluir uma nota",
            list(por_id),
            index=None,
            format_func=lambda id_: _nome_da_nota(por_id[id_]),
            placeholder="Escolha a nota",
        )
        if escolhida is None:
            return
        nota = por_id[escolhida]
        st.warning(
            f"A nota de {escapar(nota.loja.nome)}, de {nota.data_emissao:%d/%m/%Y}, "
            f"no valor de {reais(nota.valor_total)}, será excluída com todos os itens. "
            "Para recuperá-la, será preciso importar o PDF de novo."
        )
        if st.button("Excluir definitivamente"):
            excluir_nota(sessao, nota)
            st.rerun()


def _nome_da_nota(nota: Nota) -> str:
    # O número distingue duas compras na mesma loja e no mesmo dia.
    return (
        f"{nota.data_emissao:%d/%m/%Y} · {nota.loja.nome} · "
        f"nota {int(nota.chave_acesso[25:34])}"
    )
