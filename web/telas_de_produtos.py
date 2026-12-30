"""Padronizar produtos: dar nome, categoria e medida comparável aos itens."""

from itertools import groupby
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from comparador.formato import ler_numero, normalizar, numero
from comparador.modelos import Apelido, Item, Produto
from comparador.produtos import (
    CATEGORIAS,
    UNIDADES_BASE,
    Escolha,
    PadronizacaoInvalida,
    desfazer,
    editar,
    listar_apelidos,
    listar_marcas,
    listar_pendentes,
    padronizar,
)
from web.comum import abrir_sessao, templates

router = APIRouter()

CAMPOS = (
    "descricao",
    "unidade",
    "produto",
    "marca",
    "categoria",
    "unidade_base",
    "fator",
)
POR_PAGINA = 50  # o servidor aceita até mil campos por envio
MAIOR_FATOR = 1_000_000  # limite da coluna no banco


@router.get("/produtos")
def mostrar_produtos(request: Request, busca: str = "", salvos: int = 0, ver: str = ""):
    with abrir_sessao() as sessao:
        termo = normalizar(busca)
        pendentes = [
            {
                "descricao": p.descricao,
                "unidade": p.unidade,
                "produto": p.produto,
                "marca": p.marca or "",
                "categoria": p.categoria or "",
                "unidade_base": p.unidade_base,
                "fator": numero(p.fator),
                "confira": p.confira,
                "catalogo": p.catalogo,
                "sem_ficha": p.sem_ficha,
            }
            for p in listar_pendentes(sessao)
            if termo in normalizar(p.descricao)
        ]
        return pagina(request, sessao, pendentes, busca=busca, salvos=salvos, ver=ver)


@router.post("/produtos")
def salvar_produtos(
    request: Request,
    descricao: Annotated[list[str], Form()],
    unidade: Annotated[list[str], Form()],
    produto: Annotated[list[str], Form()],
    marca: Annotated[list[str], Form()],
    categoria: Annotated[list[str], Form()],
    unidade_base: Annotated[list[str], Form()],
    fator: Annotated[list[str], Form()],
    confira: Annotated[list[str] | None, Form()] = None,
    conferido: Annotated[list[str] | None, Form()] = None,
):
    """`confira` traz a posição das linhas com palpite; `conferido`, a das marcadas."""
    colunas = (descricao, unidade, produto, marca, categoria, unidade_base, fator)
    if len({len(coluna) for coluna in colunas}) != 1:
        raise HTTPException(400)
    linhas = [
        dict(zip(CAMPOS, linha, strict=True))
        | {
            "confira": str(posicao) in (confira or []),
            "conferido": str(posicao) in (conferido or []),
        }
        for posicao, linha in enumerate(zip(*colunas, strict=True))
    ]
    with abrir_sessao() as sessao:
        # Enviar o mesmo formulário duas vezes não repete o que já foi salvo.
        abertos = {(p.descricao, p.unidade): p for p in listar_pendentes(sessao)}
        linhas = [
            linha | {"catalogo": aberto.catalogo}
            for linha in linhas
            if (aberto := abertos.get((linha["descricao"], linha["unidade"])))
        ]
        try:
            escolhas = [
                validar(linha)
                for linha in linhas
                # Um palpite que ninguém conferiu nunca é salvo.
                if linha["categoria"] and (linha["conferido"] or not linha["confira"])
            ]
            if not escolhas and linhas:
                raise PadronizacaoInvalida(
                    "Marque um item conferido ou escolha a categoria de um."
                )
            padronizar(sessao, escolhas)
        except PadronizacaoInvalida as erro:
            return pagina(request, sessao, linhas, erro=str(erro))
    return RedirectResponse(f"/produtos?salvos={len(escolhas)}", status_code=303)


@router.get("/produtos/{apelido_id}")
def mostrar_padronizacao(request: Request, apelido_id: int):
    with abrir_sessao() as sessao:
        apelido = buscar_apelido(sessao, apelido_id)
        digitado = {
            "descricao": apelido.descricao_original,
            "unidade": apelido.unidade,
            "produto": apelido.produto.nome_padrao,
            "marca": apelido.marca or "",
            "categoria": apelido.produto.categoria.nome,
            "unidade_base": apelido.produto.unidade_base,
            "fator": numero(apelido.fator_conversao),
        }
        return pagina_de_edicao(request, sessao, apelido, digitado)


@router.post("/produtos/{apelido_id}")
def corrigir_padronizacao(
    request: Request,
    apelido_id: int,
    produto: Annotated[str, Form()] = "",
    marca: Annotated[str, Form()] = "",
    categoria: Annotated[str, Form()] = "",
    unidade_base: Annotated[str, Form()] = "",
    fator: Annotated[str, Form()] = "",
):
    with abrir_sessao() as sessao:
        apelido = buscar_apelido(sessao, apelido_id)
        digitado = {
            # A descrição é a da nota: não muda aqui.
            "descricao": apelido.descricao_original,
            "unidade": apelido.unidade,
            "produto": produto,
            "marca": marca,
            "categoria": categoria,
            "unidade_base": unidade_base,
            "fator": fator,
        }
        try:
            editar(sessao, apelido, validar(digitado))
        except PadronizacaoInvalida as erro:
            return pagina_de_edicao(request, sessao, apelido, digitado, str(erro))
    return RedirectResponse("/produtos?ver=catalogo&salvos=1", status_code=303)


@router.post("/produtos/{apelido_id}/desfazer")
def desfazer_produto(apelido_id: int):
    with abrir_sessao() as sessao:
        desfazer(sessao, buscar_apelido(sessao, apelido_id))
    return RedirectResponse("/produtos", status_code=303)


def buscar_apelido(sessao: Session, apelido_id: int) -> Apelido:
    apelido = sessao.get(Apelido, apelido_id)
    if apelido is None:
        raise HTTPException(404)
    return apelido


def validar(linha: dict) -> Escolha:
    nome = linha["descricao"]
    if linha["categoria"] not in CATEGORIAS or linha["unidade_base"] not in (
        UNIDADES_BASE
    ):
        raise PadronizacaoInvalida(f"{nome}: escolha a categoria e a medida.")
    try:
        fator = ler_numero(linha["fator"])
    except ValueError as erro:
        raise PadronizacaoInvalida(f"{nome}: {erro}") from None
    if not 0 < fator < MAIOR_FATOR:
        raise PadronizacaoInvalida(f"{nome}: informe quanto cada unidade contém.")
    campos = {campo: linha[campo] for campo in CAMPOS}
    return Escolha(**campos | {"fator": fator})


def pagina(
    request: Request,
    sessao: Session,
    pendentes: list[dict],
    *,
    busca: str = "",
    salvos: int = 0,
    ver: str = "",
    erro: str | None = None,
):
    apelidos = listar_apelidos(sessao)
    grupos = groupby(apelidos, key=lambda apelido: apelido.produto)
    sem_apelido = (
        select(Item.descricao_original, Item.unidade)
        .where(Item.apelido_id.is_(None))
        .distinct()
        .subquery()
    )
    faltam = sessao.scalar(select(func.count()).select_from(sem_apelido))
    if ver not in ("pendentes", "catalogo"):
        # Sem nada a fazer, abre direto no catálogo.
        ver = "pendentes" if faltam or busca or erro or not apelidos else "catalogo"
    return templates.TemplateResponse(
        request,
        "produtos.html",
        {
            "pendentes": pendentes[:POR_PAGINA],
            "total": len(pendentes),
            "ver": ver,
            "feitos": len(apelidos),
            "faltam": faltam,
            "usadas": {apelido.produto.categoria.nome for apelido in apelidos},
            "padronizados": [
                (produto, [(a, numero(a.fator_conversao)) for a in grupo])
                for produto, grupo in grupos
            ],
            **opcoes(sessao),
            "busca": busca,
            "salvos": salvos,
            "erro": erro,
        },
        status_code=422 if erro else 200,
    )


def pagina_de_edicao(
    request: Request,
    sessao: Session,
    apelido: Apelido,
    digitado: dict,
    erro: str | None = None,
):
    return templates.TemplateResponse(
        request,
        "produto.html",
        {"apelido": apelido, "digitado": digitado, "erro": erro, **opcoes(sessao)},
        status_code=422 if erro else 200,
    )


def opcoes(sessao: Session) -> dict:
    """O que os campos do produto oferecem para escolher."""
    return {
        "produtos": list(sessao.scalars(select(Produto).order_by(Produto.nome_padrao))),
        "marcas": listar_marcas(sessao),
        "categorias": CATEGORIAS,
        "medidas": UNIDADES_BASE,
    }
