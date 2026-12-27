"""Resumo de um mês e comparação entre dois meses, com gráficos em SVG.

Os gráficos saem prontos do servidor: não há biblioteca para o celular baixar.
"""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Request

from comparador.comparacao import (
    ResumoMes,
    Variacao,
    comparar,
    escolher_medida,
    explicar_por_categoria,
    gastar_por_categoria,
    gastar_por_mes,
    resumir,
)
from comparador.formato import numero, preco_por
from web.comum import abrir_sessao, templates

router = APIRouter()

NOMES = "jan fev mar abr mai jun jul ago set out nov dez".split()
MESES_NO_GRAFICO = 12
ROTULOS_QUE_CABEM = 6


def nome_do_mes(mes: date) -> str:
    return f"{NOMES[mes.month - 1]}/{mes.year}"


def quantidade(valor: Decimal) -> str:
    return numero(valor.quantize(Decimal("0.001")))


def porcentagem(valor: Decimal) -> str:
    return f"{abs(valor):.1f}%".replace(".", ",")


templates.env.filters |= {
    "preco_por": preco_por,
    "mes": nome_do_mes,
    "quantidade": quantidade,
    "porcentagem": porcentagem,
}
templates.env.globals["escolher_medida"] = escolher_medida


@router.get("/meses")
def mostrar_meses(request: Request, antes: str = "", depois: str = ""):
    with abrir_sessao() as sessao:
        gastos = gastar_por_mes(sessao)
        # Um mês sem notas aparece no gráfico, mas não há o que comparar nele.
        meses = [mes for mes, gasto in reversed(gastos) if gasto]
        if not meses:
            return templates.TemplateResponse(request, "meses.html", {"meses": []})
        mes_depois = escolher(depois, meses, meses[0])
        mes_antes = escolher(antes, meses, mes_anterior(meses, mes_depois))
        resumo = resumir(sessao, mes_depois)
        dados = {
            "meses": meses,
            "antes": mes_antes,
            "depois": mes_depois,
            "resumo": resumo,
            "incompleto": date.today().replace(day=1) in (mes_antes, mes_depois),
            "colunas": desenhar_colunas(gastos, {mes_antes, mes_depois}),
        }
        if mes_antes == mes_depois:
            dados |= resumir_para_a_tela(resumo)
        else:
            dados |= comparar_para_a_tela(resumir(sessao, mes_antes), resumo)
        return templates.TemplateResponse(request, "meses.html", dados)


def escolher(texto: str, meses: list[date], padrao: date) -> date:
    """Lê "2026-01". Um mês sem notas, ou um texto qualquer, vira o padrão."""
    return next((mes for mes in meses if f"{mes:%Y-%m}" == texto), padrao)


def mes_anterior(meses: list[date], depois: date) -> date:
    return next((mes for mes in meses if mes < depois), depois)


def resumir_para_a_tela(resumo: ResumoMes) -> dict:
    gastos = gastar_por_categoria(resumo)
    maior = max(map(abs, gastos.values()), default=0)
    return {
        "gastos": [
            (nome, gasto, largura(gasto, maior)) for nome, gasto in gastos.items()
        ],
        "consumos": sorted(resumo.consumos.values(), key=lambda c: -c.gasto),
        "pendente": resumo.sem_padronizar,
    }


def comparar_para_a_tela(antes: ResumoMes, depois: ResumoMes) -> dict:
    categorias = explicar_por_categoria(antes, depois)
    total = sum(categorias.values(), Variacao())
    causas = {
        "Preços": total.efeito_preco,
        "Quantidades": total.efeito_quantidade,
        "Entrou ou saiu": total.entrou_ou_saiu,
    }
    maior_causa = max(map(abs, causas.values()))
    maior_categoria = max((abs(v.total) for v in categorias.values()), default=0)
    return {
        "total": total,
        "percentual": total.total / total.antes * 100 if total.antes else None,
        "causas": [
            (n, valor, largura(valor, maior_causa)) for n, valor in causas.items()
        ],
        "categorias": [
            (nome, variacao, largura(variacao.total, maior_categoria))
            for nome, variacao in categorias.items()
        ],
        "comparacoes": comparar(antes, depois),
        "pendente": antes.sem_padronizar + depois.sem_padronizar,
    }


def largura(valor: Decimal, maior: Decimal) -> float:
    """De 0 a 100, em relação à maior barra."""
    return round(float(abs(valor) / maior * 100), 1) if maior else 0


def desenhar_colunas(
    gastos: list[tuple[date, Decimal]], escolhidos: set[date]
) -> list[dict]:
    """Posições das colunas em um desenho de 320 x 150, com a base em y = 126."""
    gastos = gastos[-MESES_NO_GRAFICO:]
    maior = max(gasto for _, gasto in gastos) or 1
    faixa = 320 / len(gastos)
    espessura = min(24, faixa - 4)
    colunas = []
    for posicao, (mes, gasto) in enumerate(gastos):
        altura = float(gasto / maior) * 100
        centro = faixa * (posicao + 0.5)
        topo, raio = 126 - altura, min(4, altura)
        esquerda, direita = centro - espessura / 2, centro + espessura / 2
        escolhido = mes in escolhidos
        colunas.append(
            {
                "mes": mes,
                "gasto": gasto,
                "centro": round(centro, 1),
                "topo": round(topo, 1),
                "escolhido": escolhido,
                # Com muitos meses, só os comparados têm rótulo; a tabela traz todos.
                "rotulo": (
                    f"{round(gasto):,}".replace(",", ".")
                    if escolhido or len(gastos) <= ROTULOS_QUE_CABEM
                    else ""
                ),
                # Cantos arredondados só no topo; a base fica reta.
                "desenho": (
                    f"M{esquerda:.1f} 126V{topo + raio:.1f}"
                    f"Q{esquerda:.1f} {topo:.1f} {esquerda + raio:.1f} {topo:.1f}"
                    f"H{direita - raio:.1f}"
                    f"Q{direita:.1f} {topo:.1f} {direita:.1f} {topo + raio:.1f}V126Z"
                ),
            }
        )
    return colunas
