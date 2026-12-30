"""Padronização: liga as descrições das notas a produtos comparáveis."""

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from decimal import Decimal

from sqlalchemy import delete, func, select, union, update
from sqlalchemy.orm import Session, contains_eager, joinedload

from comparador.abreviacoes import ABREVIACOES
from comparador.formato import normalizar
from comparador.modelos import Apelido, Categoria, CodigoDeBarras, Item, Produto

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
    marca: str | None = None
    # O tipo é um palpite: só é salvo depois que a pessoa confere.
    confira: bool = False


def sugerir(descricao: str, unidade: str, marcas: Iterable[str] = ()) -> Escolha:
    """Sugere nome, marca, unidade-base e fator a partir do texto da nota."""
    achado = EMBALAGEM.search(descricao)
    nome = " ".join(EMBALAGEM.sub(" ", descricao).split()) or descricao
    nome, marca = separar_marca(nome, marcas, inteira=achado is not None)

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

    return Escolha(
        descricao, unidade, nome.capitalize(), None, unidade_base, fator, marca
    )


def separar_marca(
    nome: str, marcas: Iterable[str], *, inteira: bool
) -> tuple[str, str | None]:
    """Tira do nome uma marca já usada: "LTE INT ITAMBE" vira "LTE INT" e "Itambé".

    Uma descrição que ainda mostra o tamanho está inteira. Sem ele, a nota pode ter
    cortado o fim da marca.
    """
    palavras = nome.split()
    lidas = [normalizar(palavra) for palavra in palavras]
    # As mais compridas primeiro: "Porto Alegre" antes de "Porto".
    for marca in sorted(marcas, key=len, reverse=True):
        partes = normalizar(marca).split()
        for inicio in range(len(lidas) - len(partes) + 1):
            fim = inicio + len(partes)
            trecho = lidas[inicio:fim]
            if trecho == partes or (
                not inteira and fim == len(lidas) and _cortada(trecho, partes)
            ):
                resto = palavras[:inicio] + palavras[fim:]
                # Em "COCA COLA", a marca também é o nome.
                return " ".join(resto) or nome, marca
    return nome, None


def _cortada(trecho: list[str], partes: list[str]) -> bool:
    """A nota corta descrições longas: "PORTO ALEGR" é Porto Alegre."""
    return (
        trecho[:-1] == partes[:-1]
        and len(trecho[-1]) >= 4
        and partes[-1].startswith(trecho[-1])
    )


def achar_tipo(nome: str, tipos: Iterable[Produto]) -> Produto | None:
    """O tipo cujas palavras estão todas no nome: "LTE UHT INT" é Leite integral.

    A primeira palavra precisa ser a mesma, porque é ela que diz o que é o produto:
    "FARINHA ARROZ" não é Arroz. Se dois tipos servem igualmente, nenhum é sugerido.
    """
    lidas = normalizar(nome).split()
    achados: dict[int, list[Produto]] = {}
    for tipo in tipos:
        partes = _palavras(tipo.nome_padrao)
        if (
            lidas
            and partes
            and _mesma_palavra(lidas[0], partes[0])
            and all(any(_mesma_palavra(li, parte) for li in lidas) for parte in partes)
        ):
            achados.setdefault(len(partes), []).append(tipo)
    # "Leite integral" vale mais do que "Leite".
    melhores = achados[max(achados)] if achados else []
    return melhores[0] if len(melhores) == 1 else None


def _palavras(texto: str) -> list[str]:
    """Sem as de ligação, como "de"."""
    palavras = normalizar(texto).split()
    return [palavra for palavra in palavras if len(palavra) > 2] or palavras


def _mesma_palavra(lida: str, inteira: str) -> bool:
    """Aceita abreviação, plural e palavra cortada: "LTE", "OVOS" e "DETERG"."""
    if len(lida) >= 4 and inteira.startswith(lida):
        return True
    significados = normalizar(ABREVIACOES.get(lida, lida)).split()
    return inteira.removesuffix("s") in {s.removesuffix("s") for s in significados}


def buscar_produto(sessao: Session, nome: str) -> Produto | None:
    """Ignora maiúsculas, para não criar "Arroz" e "arroz"."""
    return sessao.scalar(
        select(Produto).where(func.lower(Produto.nome_padrao) == func.lower(nome))
    )


def listar_marcas(sessao: Session) -> list[str]:
    """As marcas das notas e as dos códigos lidos antes da primeira compra."""
    marcas = union(
        *(
            select(tabela.marca).where(tabela.marca.is_not(None))
            for tabela in (Apelido, CodigoDeBarras)
        )
    ).subquery()
    return list(sessao.scalars(select(marcas.c.marca).order_by(marcas.c.marca)))


def listar_pendentes(sessao: Session) -> list[Escolha]:
    """Sugestões para cada descrição ainda sem produto."""
    marcas = listar_marcas(sessao)
    # Se "LTE INT ITAMBE" já é Leite integral, "LTE INT" com outra marca também é.
    conhecidos = {}
    for apelido in listar_apelidos(sessao):
        antiga = sugerir(apelido.descricao_original, apelido.unidade, marcas)
        conhecidos[normalizar(antiga.produto)] = apelido.produto
    tipos = list(dict.fromkeys(conhecidos.values()))
    # O nome igual ao de um produto vale mais do que a descrição parecida.
    conhecidos |= {normalizar(tipo.nome_padrao): tipo for tipo in tipos}
    exatos = _listar_exatos(sessao)

    consulta = (
        select(Item.descricao_original, Item.unidade)
        .where(Item.apelido_id.is_(None))
        .distinct()
        .order_by(Item.descricao_original, Item.unidade)
    )
    pendentes = []
    for descricao, unidade in sessao.execute(consulta):
        escolha = sugerir(descricao, unidade, marcas)
        produto = conhecidos.get(normalizar(escolha.produto))
        if produto is None or produto.unidade_base != escolha.unidade_base:
            servem = [t for t in tipos if t.unidade_base == escolha.unidade_base]
            produto = achar_tipo(escolha.produto, servem) or _achar_pelo_codigo(
                escolha, exatos
            )
            escolha = replace(escolha, confira=produto is not None)
        if produto:
            escolha = replace(
                escolha,
                produto=produto.nome_padrao,
                categoria=produto.categoria.nome,
            )
        pendentes.append(escolha)
    # Primeiro os que já têm tipo: basta conferir.
    return sorted(pendentes, key=lambda escolha: escolha.categoria is None)


def _listar_exatos(sessao: Session) -> dict[tuple, list[Produto]]:
    """Os tipos dos códigos lidos antes da compra, por marca, tamanho e medida."""
    consulta = (
        select(CodigoDeBarras.marca, CodigoDeBarras.tamanho, Produto)
        .join(Produto, Produto.id == CodigoDeBarras.produto_id)
        .options(joinedload(Produto.categoria))
    )
    exatos: dict[tuple, list[Produto]] = {}
    for marca, tamanho, tipo in sessao.execute(consulta):
        tipos = exatos.setdefault((normalizar(marca), tamanho, tipo.unidade_base), [])
        if tipo not in tipos:
            tipos.append(tipo)
    return exatos


def _achar_pelo_codigo(escolha: Escolha, exatos: dict) -> Produto | None:
    """Um tipo já confirmado no mercado para a mesma marca e o mesmo tamanho."""
    chave = (normalizar(escolha.marca or ""), escolha.fator, escolha.unidade_base)
    lidas = normalizar(escolha.produto).split()
    # A mesma marca faz arroz e feijão de 1 kg: alguma palavra precisa combinar.
    achados = [
        tipo
        for tipo in exatos.get(chave, [])
        if any(
            _mesma_palavra(li, p) for li in lidas for p in _palavras(tipo.nome_padrao)
        )
    ]
    return achados[0] if len(achados) == 1 else None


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
    apelido = Apelido(
        descricao_original=escolha.descricao,
        unidade=escolha.unidade,
        produto=_obter_produto(sessao, escolha),
        marca=arrumar_marca(sessao, escolha.marca),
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


def _arrumar(texto: str | None) -> str:
    return " ".join((texto or "").split())


def arrumar_marca(sessao: Session, texto: str | None) -> str | None:
    """Reaproveita a grafia já usada, para "itambe" e "Itambé" serem a mesma marca."""
    digitada = _arrumar_marca(texto)
    usadas = {normalizar(marca): marca for marca in listar_marcas(sessao)}
    return usadas.get(normalizar(digitada or ""), digitada)


def _arrumar_marca(texto: str | None) -> str | None:
    """Um traço ou um ponto não é marca."""
    return _arrumar(texto) if normalizar(texto or "") else None


def _obter_produto(sessao: Session, escolha: Escolha) -> Produto:
    """Encontra o produto pelo nome ou cria um novo."""
    nome = _arrumar(escolha.produto)
    if not nome:
        raise PadronizacaoInvalida(f"{escolha.descricao}: informe o produto.")

    produto = buscar_produto(sessao, nome)
    if produto is None:
        return Produto(
            nome_padrao=nome,
            categoria=_obter_categoria(sessao, escolha.categoria),
            unidade_base=escolha.unidade_base,
        )
    # Misturar kg com unidades no mesmo produto tornaria a comparação errada.
    if (produto.unidade_base, produto.categoria.nome) != (
        escolha.unidade_base,
        escolha.categoria,
    ):
        raise PadronizacaoInvalida(
            f"{escolha.descricao}: o produto {produto.nome_padrao} já existe em "
            f"{produto.categoria.nome}, medido em {produto.unidade_base}. "
            "Use os mesmos valores ou outro nome."
        )
    return produto


def _obter_categoria(sessao: Session, nome: str) -> Categoria:
    return sessao.scalar(select(Categoria).where(Categoria.nome == nome)) or Categoria(
        nome=nome
    )


def editar(sessao: Session, apelido: Apelido, escolha: Escolha) -> None:
    """Corrige uma padronização. Os itens das notas acompanham o apelido."""
    antigo = apelido.produto
    nome = _arrumar(escolha.produto)
    existente = buscar_produto(sessao, nome)
    if normalizar(nome) == normalizar(antigo.nome_padrao) and existente in (
        None,
        antigo,
    ):
        # Continua o mesmo produto: nome e categoria valem para todas as marcas dele.
        if escolha.unidade_base != antigo.unidade_base and _tem_outros(sessao, apelido):
            raise PadronizacaoInvalida(
                f"{antigo.nome_padrao} tem outros itens medidos em "
                f"{antigo.unidade_base}. Use a mesma medida ou outro nome."
            )
        if escolha.unidade_base != antigo.unidade_base:
            # O tamanho destes códigos estava na medida antiga: o site pergunta de novo.
            sessao.execute(
                delete(CodigoDeBarras).where(CodigoDeBarras.produto_id == antigo.id)
            )
        antigo.nome_padrao = nome
        antigo.categoria = _obter_categoria(sessao, escolha.categoria)
        antigo.unidade_base = escolha.unidade_base
    else:
        apelido.produto = _obter_produto(sessao, escolha)

    apelido.fator_conversao = escolha.fator
    apelido.marca = marca = _arrumar_marca(escolha.marca)
    sessao.flush()
    # Corrigir a grafia da marca, como um acento, vale para todos os itens dela.
    for grafia in listar_marcas(sessao):
        if marca and grafia != marca and normalizar(grafia) == normalizar(marca):
            for tabela in (Apelido, CodigoDeBarras):
                sessao.execute(
                    update(tabela).where(tabela.marca == grafia).values(marca=marca)
                )
    novo = apelido.produto
    if novo is not antigo and novo.unidade_base == antigo.unidade_base:
        if not _tem_apelidos(sessao, antigo):
            # Os dois viraram um: os códigos nunca comprados vão junto.
            sessao.execute(
                update(CodigoDeBarras)
                .where(CodigoDeBarras.produto_id == antigo.id)
                .values(produto_id=novo.id)
            )
    _apagar_se_vazio(sessao, antigo)
    sessao.commit()


def _tem_outros(sessao: Session, apelido: Apelido) -> bool:
    outros = select(Apelido.id).where(
        Apelido.produto_id == apelido.produto_id, Apelido.id != apelido.id
    )
    return sessao.scalar(outros.limit(1)) is not None


def _tem_apelidos(sessao: Session, produto: Produto) -> bool:
    apelidos = select(Apelido.id).where(Apelido.produto == produto)
    return sessao.scalar(apelidos.limit(1)) is not None


def _apagar_se_vazio(sessao: Session, produto: Produto) -> None:
    """Um produto sem apelidos não tem itens e só ocuparia o nome.

    O banco apaga junto os códigos nunca comprados dele.
    """
    if not _tem_apelidos(sessao, produto):
        sessao.delete(produto)


def listar_apelidos(sessao: Session) -> list[Apelido]:
    return list(
        sessao.scalars(
            select(Apelido)
            .join(Apelido.produto)
            .options(contains_eager(Apelido.produto).joinedload(Produto.categoria))
            .order_by(Produto.nome_padrao, Apelido.descricao_original)
        )
    )


def desfazer(sessao: Session, apelido: Apelido) -> None:
    """Remove o apelido; os itens voltam a ficar pendentes."""
    produto = apelido.produto
    sessao.delete(apelido)
    sessao.flush()
    _apagar_se_vazio(sessao, produto)
    sessao.commit()
