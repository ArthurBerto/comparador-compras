"""Lista de preços pagos, com o texto usado para encontrar cada item."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from comparador.formato import normalizar
from comparador.modelos import Apelido, Categoria, Item, Loja, Nota, Produto
from comparador.produtos import sugerir

# Abreviações comuns nas notas. Elas só ampliam a busca: um significado a mais pode
# trazer um resultado extra, mas nunca muda um preço.
ABREVIACOES = {
    "acuc": "açúcar",
    "amac": "amaciante",
    "arr": "arroz",
    "bat": "batata",
    "bco": "branco",
    "bcos": "branco",
    "bisc": "biscoito bolacha",
    "bol": "bolacha biscoito",
    "bov": "bovino",
    "cerv": "cerveja",
    "ch": "chocolate",
    "choc": "chocolate",
    "cond": "condensado condicionador",
    "cr": "creme",
    "crem": "creme",
    "desc": "descartável",
    "desin": "desinfetante",
    "desinf": "desinfetante",
    "desn": "desnatado",
    "det": "detergente",
    "ext": "extrato",
    "far": "farinha",
    "feij": "feijão",
    "fgo": "frango",
    "frgo": "frango",
    "gde": "grande",
    "gelat": "gelatina",
    "hig": "higiênico",
    "int": "integral",
    "iog": "iogurte",
    "lav": "lava",
    "ling": "linguiça",
    "lte": "leite",
    "mac": "macarrão",
    "mant": "manteiga",
    "marg": "margarina",
    "mol": "molho",
    "mist": "mistura",
    "muss": "mussarela muçarela",
    "nect": "néctar",
    "ol": "óleo",
    "pap": "papel",
    "pres": "presunto",
    "pto": "preto",
    "qjo": "queijo",
    "queij": "queijo",
    "ref": "refinado",
    "refr": "refrigerante",
    "refri": "refrigerante",
    "refrig": "refrigerante",
    "req": "requeijão",
    "sab": "sabão sabonete",
    "sabon": "sabonete",
    "sh": "shampoo",
    "suc": "suco",
    "tom": "tomate",
    "trig": "trigo",
}


@dataclass(frozen=True)
class Compra:
    data: date
    loja: str
    preco: Decimal  # por kg, L ou un
    pago: Decimal  # por unidade vendida: o preço da prateleira
    embalagem: Decimal  # quantos kg, L ou un há em cada unidade vendida
    marca: str | None = None
    # Como veio na nota: é o que liga um código de barras a esta compra.
    descricao: str = ""
    unidade: str = ""


@dataclass
class ItemPago:
    """Um produto, ou uma descrição da nota que ainda não foi padronizada."""

    id: str  # identifica o item no endereço da página
    nome: str
    unidade: str
    padronizado: bool
    categoria: str | None = None
    descricoes: list[str] = field(default_factory=list)
    compras: list[Compra] = field(default_factory=list)  # da mais recente à antiga

    @property
    def texto_de_busca(self) -> str:
        """Nome, categoria, marcas e descrições, com as abreviações por extenso."""
        marcas = [compra.marca for compra in self.compras if compra.marca]
        texto = normalizar(
            " ".join([self.nome, self.categoria or "", *marcas, *self.descricoes])
        )
        extenso = (ABREVIACOES.get(palavra, "") for palavra in texto.split())
        # dict.fromkeys remove as palavras repetidas e mantém a ordem.
        return " ".join(
            dict.fromkeys(normalizar(f"{texto} {' '.join(extenso)}").split())
        )


def listar_precos(sessao: Session) -> list[ItemPago]:
    """Todos os itens já comprados, do comprado há menos tempo ao mais antigo."""
    consulta = (
        select(
            Item.descricao_original,
            Item.unidade,
            Item.quantidade,
            Item.preco_unitario,
            Item.valor_total,
            Nota.data_emissao,
            Loja.nome.label("loja"),
            Apelido.fator_conversao,
            Apelido.marca,
            Produto.id.label("produto_id"),
            Produto.nome_padrao,
            Produto.unidade_base,
            Categoria.nome.label("categoria"),
        )
        .join(Nota, Item.nota_id == Nota.id)
        .join(Loja, Nota.loja_id == Loja.id)
        .outerjoin(Apelido, Item.apelido_id == Apelido.id)
        .outerjoin(Produto, Apelido.produto_id == Produto.id)
        .outerjoin(Categoria, Produto.categoria_id == Categoria.id)
        .where(Item.valor_total > 0)  # um brinde não é referência de preço
        .order_by(Nota.data_emissao.desc(), Item.id.desc())
    )
    itens: dict[str, ItemPago] = {}
    for linha in sessao.execute(consulta):
        if linha.produto_id is None:
            # Sem padronizar, a unidade e o tamanho são os que a descrição sugere.
            sugestao = sugerir(linha.descricao_original, linha.unidade)
            fator = sugestao.fator
            chave = f"{linha.descricao_original}|{linha.unidade}"
            novo = ItemPago(
                chave, linha.descricao_original, sugestao.unidade_base, False
            )
        else:
            fator = linha.fator_conversao
            chave = str(linha.produto_id)
            novo = ItemPago(
                chave, linha.nome_padrao, linha.unidade_base, True, linha.categoria
            )
        item = itens.setdefault(chave, novo)
        if linha.descricao_original not in item.descricoes:
            item.descricoes.append(linha.descricao_original)
        item.compras.append(
            Compra(
                data=linha.data_emissao,
                loja=linha.loja,
                preco=linha.valor_total / (linha.quantidade * fator),
                pago=linha.preco_unitario,
                embalagem=fator,
                marca=linha.marca,
                descricao=linha.descricao_original,
                unidade=linha.unidade,
            )
        )
    return list(itens.values())
