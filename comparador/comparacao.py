"""Resumo de um mês e comparação entre dois meses."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from comparador.modelos import Apelido, Categoria, Item, Nota, Produto

ZERO = Decimal("0")
CENTAVO = Decimal("0.01")


@dataclass(frozen=True)
class Consumo:
    """Tudo o que foi comprado de um produto em um mês, na unidade-base."""

    produto: str
    categoria: str
    unidade: str
    quantidade: Decimal
    gasto: Decimal
    menor_embalagem: Decimal = Decimal(1)  # na unidade-base
    maior_embalagem: Decimal = Decimal(1)

    @property
    def preco(self) -> Decimal:
        """Preço médio, ponderado pela quantidade."""
        return self.gasto / self.quantidade


def escolher_medida(*consumos: Consumo | None) -> Decimal:
    """Em que quantidade mostrar o preço, com a mesma regra de web/static/preco.js.

    Por kg, um chocolate de 41,5 g parece custar uma fortuna. Com um tamanho só, vale
    o preço da embalagem; com vários, todos pequenos, o de 100 g ou 100 ml.
    """
    comprados = [consumo for consumo in consumos if consumo]
    maior = max(consumo.maior_embalagem for consumo in comprados)
    if maior == min(consumo.menor_embalagem for consumo in comprados):
        return maior
    return Decimal("0.1") if maior < 1 and comprados[0].unidade != "un" else Decimal(1)


@dataclass(frozen=True)
class ResumoMes:
    total_pago: Decimal
    consumos: dict[int, Consumo]  # por id do produto
    sem_padronizar: Decimal

    @property
    def ajustes(self) -> Decimal:
        """Descontos (negativo) ou acréscimos, que não pertencem a um item."""
        itens = sum((c.gasto for c in self.consumos.values()), self.sem_padronizar)
        return self.total_pago - itens


@dataclass(frozen=True)
class Variacao:
    """Diferença de gasto, dividida em causas que somam exatamente o total."""

    antes: Decimal = ZERO
    depois: Decimal = ZERO
    efeito_preco: Decimal = ZERO
    efeito_quantidade: Decimal = ZERO
    entrou_ou_saiu: Decimal = ZERO

    @property
    def total(self) -> Decimal:
        return self.depois - self.antes

    def __add__(self, outra: "Variacao") -> "Variacao":
        return Variacao(
            self.antes + outra.antes,
            self.depois + outra.depois,
            self.efeito_preco + outra.efeito_preco,
            self.efeito_quantidade + outra.efeito_quantidade,
            self.entrou_ou_saiu + outra.entrou_ou_saiu,
        )


@dataclass(frozen=True)
class Comparacao:
    """Um produto nos dois meses. None indica que não foi comprado."""

    antes: Consumo | None
    depois: Consumo | None

    @property
    def consumo(self) -> Consumo:
        return self.depois or self.antes

    @property
    def variacao(self) -> Variacao:
        antes, depois = self.antes, self.depois
        if antes is None:
            return Variacao(depois=depois.gasto, entrou_ou_saiu=depois.gasto)
        if depois is None:
            return Variacao(antes=antes.gasto, entrou_ou_saiu=-antes.gasto)

        # A média dos dois meses reparte a variação sem favorecer nenhum deles e
        # sem deixar sobra.
        quantidade_media = (antes.quantidade + depois.quantidade) / 2
        efeito_preco = ((depois.preco - antes.preco) * quantidade_media).quantize(
            CENTAVO
        )
        # Equivale a (variação da quantidade) x (preço médio); obtido por diferença
        # para o arredondamento não impedir a soma de fechar.
        return Variacao(
            antes.gasto,
            depois.gasto,
            efeito_preco=efeito_preco,
            efeito_quantidade=depois.gasto - antes.gasto - efeito_preco,
        )

    @property
    def variacao_do_preco(self) -> Decimal | None:
        """Variação percentual do preço médio, quando há como calcular."""
        if not (self.antes and self.depois and self.antes.preco):
            return None
        return (self.depois.preco / self.antes.preco - 1) * 100


def gastar_por_mes(sessao: Session) -> list[tuple[date, Decimal]]:
    """Total pago em cada mês, do mais antigo ao mais recente, sem pular nenhum."""
    mes = cast(func.date_trunc("month", Nota.data_emissao), Date)
    gastos = dict(
        sessao.execute(select(mes, func.sum(Nota.valor_total)).group_by(mes)).all()
    )
    if not gastos:
        return []
    meses = [min(gastos)]
    while meses[-1] < max(gastos):
        meses.append(proximo_mes(meses[-1]))
    return [(mes, gastos.get(mes, ZERO)) for mes in meses]


def proximo_mes(mes: date) -> date:
    return date(mes.year + mes.month // 12, mes.month % 12 + 1, 1)


def resumir(sessao: Session, mes: date) -> ResumoMes:
    """Resume as notas do mês, que é indicado pelo seu primeiro dia."""
    no_mes = (Nota.data_emissao >= mes, Nota.data_emissao < proximo_mes(mes))

    linhas = sessao.execute(
        select(
            Produto.id,
            Produto.nome_padrao,
            Categoria.nome,
            Produto.unidade_base,
            func.sum(Item.quantidade * Apelido.fator_conversao),
            func.sum(Item.valor_total),
            func.min(Apelido.fator_conversao),
            func.max(Apelido.fator_conversao),
        )
        .join(Nota, Nota.id == Item.nota_id)
        .join(Apelido, Apelido.id == Item.apelido_id)
        .join(Produto, Produto.id == Apelido.produto_id)
        .join(Categoria, Categoria.id == Produto.categoria_id)
        .where(*no_mes)
        .group_by(Produto.id, Categoria.nome)
    )
    sem_padronizar = sessao.scalar(
        select(func.coalesce(func.sum(Item.valor_total), ZERO))
        .join(Nota, Nota.id == Item.nota_id)
        .where(*no_mes, Item.apelido_id.is_(None))
    )
    total_pago = sessao.scalar(
        select(func.coalesce(func.sum(Nota.valor_total), ZERO)).where(*no_mes)
    )
    return ResumoMes(
        total_pago=total_pago,
        consumos={id_: Consumo(*resto) for id_, *resto in linhas},
        sem_padronizar=sem_padronizar,
    )


def comparar(antes: ResumoMes, depois: ResumoMes) -> list[Comparacao]:
    """Um registro por produto, do que mais mudou para o que menos mudou."""
    comparacoes = [
        Comparacao(antes.consumos.get(id_), depois.consumos.get(id_))
        for id_ in antes.consumos.keys() | depois.consumos.keys()
    ]
    return sorted(
        comparacoes, key=lambda c: (-abs(c.variacao.total), c.consumo.produto)
    )


def somar_por_categoria(comparacoes: list[Comparacao]) -> dict[str, Variacao]:
    somas: dict[str, Variacao] = defaultdict(Variacao)
    for comparacao in comparacoes:
        somas[comparacao.consumo.categoria] += comparacao.variacao
    return dict(sorted(somas.items(), key=lambda par: -abs(par[1].total)))


def explicar_por_categoria(antes: ResumoMes, depois: ResumoMes) -> dict[str, Variacao]:
    """Categorias e o que não pertence a nenhuma. Juntas, somam o total pago."""
    linhas = somar_por_categoria(comparar(antes, depois))
    for nome, valor_antes, valor_depois in (
        ("Sem padronizar", antes.sem_padronizar, depois.sem_padronizar),
        ("Descontos e acréscimos", antes.ajustes, depois.ajustes),
    ):
        if valor_antes or valor_depois:
            linhas[nome] = Variacao(
                valor_antes, valor_depois, entrou_ou_saiu=valor_depois - valor_antes
            )
    return linhas


def gastar_por_categoria(resumo: ResumoMes) -> dict[str, Decimal]:
    """Gasto de um mês, da maior categoria à menor. Soma o total pago."""
    gastos: dict[str, Decimal] = defaultdict(Decimal)
    for consumo in resumo.consumos.values():
        gastos[consumo.categoria] += consumo.gasto
    linhas = dict(sorted(gastos.items(), key=lambda par: -par[1]))
    if resumo.sem_padronizar:
        linhas["Sem padronizar"] = resumo.sem_padronizar
    if resumo.ajustes:
        linhas["Descontos e acréscimos"] = resumo.ajustes
    return linhas
