"""Tela de comparação: resumo de um mês e diferenças entre dois meses."""

from collections import defaultdict
from datetime import date
from decimal import Decimal

import streamlit as st
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from comparador.comparacao import (
    Comparacao,
    ResumoMes,
    Variacao,
    comparar,
    listar_meses,
    resumir,
    somar_por_categoria,
)
from comparador.formato import reais

REAIS = st.column_config.NumberColumn(format="R$ %.2f")
# No formato do navegador: "3.000" seria lido como três mil.
QUANTIDADE = st.column_config.NumberColumn(format="localized")
DIFERENCA = st.column_config.NumberColumn(format="%+.2f")


def mostrar(engine: Engine) -> None:
    st.header("Comparar meses")
    with Session(engine) as sessao:
        meses = listar_meses(sessao)
        if not meses:
            st.write("Nenhuma nota salva.")
            return
        if len(meses) == 1:
            st.info(
                f"Só há notas de {_nome(meses[0])}. A comparação aparece quando "
                "houver notas de outro mês."
            )
            _mostrar_resumo(resumir(sessao, meses[0]))
            return

        esquerda, direita = st.columns(2)
        antes = esquerda.selectbox("De", meses, index=1, format_func=_nome)
        depois = direita.selectbox("Para", meses, index=0, format_func=_nome)
        if antes == depois:
            _mostrar_resumo(resumir(sessao, depois))
        else:
            if date.today().replace(day=1) in (antes, depois):
                st.caption("O mês atual ainda não terminou: as quantidades vão mudar.")
            _mostrar_comparacao(resumir(sessao, antes), resumir(sessao, depois))


def _mostrar_resumo(resumo: ResumoMes) -> None:
    st.metric("Total pago", reais(resumo.total_pago))
    _avisar_pendentes(resumo)

    consumos = sorted(resumo.consumos.values(), key=lambda c: -c.gasto)
    por_categoria: dict[str, Decimal] = defaultdict(Decimal)
    for consumo in consumos:
        por_categoria[consumo.categoria] += consumo.gasto
    st.subheader("Por categoria")
    linhas = sorted(por_categoria.items(), key=lambda par: -par[1])
    if resumo.sem_padronizar:
        linhas.append(("Sem padronizar", resumo.sem_padronizar))
    if resumo.ajustes:
        linhas.append(("Descontos e acréscimos", resumo.ajustes))
    st.dataframe(
        [{"Categoria": nome, "Gasto": float(gasto)} for nome, gasto in linhas],
        hide_index=True,
        width="stretch",
        column_config={"Gasto": REAIS},
    )

    if consumos:
        st.subheader("Por item")
        st.dataframe(
            [
                {
                    "Produto": c.produto,
                    "Categoria": c.categoria,
                    "Quantidade": float(c.quantidade),
                    "Unidade": c.unidade,
                    "Preço médio": float(c.preco),
                    "Gasto": float(c.gasto),
                }
                for c in consumos
            ],
            hide_index=True,
            width="stretch",
            column_config={
                "Quantidade": QUANTIDADE,
                "Preço médio": REAIS,
                "Gasto": REAIS,
            },
        )


def _mostrar_comparacao(antes: ResumoMes, depois: ResumoMes) -> None:
    diferenca = depois.total_pago - antes.total_pago
    st.metric(
        "Total pago",
        reais(depois.total_pago),
        delta=f"{diferenca:+.2f}".replace(".", ","),
        delta_color="inverse",  # gastar mais aparece em vermelho
    )
    _avisar_pendentes(antes, depois)

    comparacoes = comparar(antes, depois)
    categorias = somar_por_categoria(comparacoes)
    # Estas linhas fazem a tabela somar o total pago.
    for nome, valor_antes, valor_depois in (
        ("Sem padronizar", antes.sem_padronizar, depois.sem_padronizar),
        ("Descontos e acréscimos", antes.ajustes, depois.ajustes),
    ):
        if valor_antes or valor_depois:
            categorias[nome] = Variacao(
                valor_antes, valor_depois, entrou_ou_saiu=valor_depois - valor_antes
            )
    categorias["Total"] = sum(categorias.values(), Variacao())

    st.subheader("Por categoria")
    st.dataframe(
        [
            {"Categoria": nome} | _colunas(variacao)
            for nome, variacao in categorias.items()
        ],
        hide_index=True,
        width="stretch",
        column_config=_formatos(),
    )
    with st.expander("Como ler esta tabela"):
        st.markdown(
            "- **Efeito preço:** quanto o gasto mudou porque o preço mudou.\n"
            "- **Efeito quantidade:** quanto mudou porque você comprou mais ou menos.\n"
            "- **Entrou ou saiu:** itens comprados em só um dos meses, sem preço "
            "para comparar. Reúne também descontos e itens sem padronizar.\n\n"
            "As três colunas somam a variação."
        )

    if comparacoes:
        st.subheader("Por item")
        st.dataframe(
            [_linha_do_item(comparacao) for comparacao in comparacoes],
            hide_index=True,
            width="stretch",
            column_config=_formatos()
            | {
                "Preço antes": REAIS,
                "Preço depois": REAIS,
                "Preço %": st.column_config.NumberColumn(format="%+.1f%%"),
                "Qtd. antes": QUANTIDADE,
                "Qtd. depois": QUANTIDADE,
            },
        )


def _linha_do_item(comparacao: Comparacao) -> dict:
    antes, depois = comparacao.antes, comparacao.depois
    percentual = comparacao.variacao_do_preco
    return {
        "Produto": comparacao.consumo.produto,
        "Unidade": comparacao.consumo.unidade,
        "Preço antes": float(antes.preco) if antes else None,
        "Preço depois": float(depois.preco) if depois else None,
        "Preço %": float(percentual) if percentual is not None else None,
        "Qtd. antes": float(antes.quantidade) if antes else 0.0,
        "Qtd. depois": float(depois.quantidade) if depois else 0.0,
    } | _colunas(comparacao.variacao)


def _colunas(variacao: Variacao) -> dict:
    return {
        "Antes": float(variacao.antes),
        "Depois": float(variacao.depois),
        "Variação": float(variacao.total),
        "Efeito preço": float(variacao.efeito_preco),
        "Efeito quantidade": float(variacao.efeito_quantidade),
        "Entrou ou saiu": float(variacao.entrou_ou_saiu),
    }


def _formatos() -> dict:
    return {
        "Antes": REAIS,
        "Depois": REAIS,
        "Variação": DIFERENCA,
        "Efeito preço": DIFERENCA,
        "Efeito quantidade": DIFERENCA,
        "Entrou ou saiu": DIFERENCA,
    }


def _avisar_pendentes(*resumos: ResumoMes) -> None:
    pendente = sum(resumo.sem_padronizar for resumo in resumos)
    if pendente:
        st.warning(
            f"{reais(pendente)} em itens sem padronizar ficam fora da análise por "
            "item. Padronize-os na aba Produtos."
        )


def _nome(mes: date) -> str:
    return f"{mes:%m/%Y}"
