"""Padronizar produtos: dar nome, categoria e medida comparável aos itens."""

from itertools import groupby
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from comparador.busca import normalizar
from comparador.formato import ler_numero, numero
from comparador.modelos import Apelido, Produto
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
from web.comum import abrir_sessao, templates

router = APIRouter()

CAMPOS = ("descricao", "unidade", "produto", "categoria", "unidade_base", "fator")
POR_PAGINA = 50  # o servidor aceita até mil campos por envio
MAIOR_FATOR = 1_000_000  # limite da coluna no banco


@router.get("/produtos")
def mostrar_produtos(request: Request, busca: str = "", salvos: int = 0):
    with abrir_sessao() as sessao:
        termo = normalizar(busca)
        pendentes = [
            {
                "descricao": p.descricao,
                "unidade": p.unidade,
                "produto": p.produto,
                "categoria": p.categoria or "",
                "unidade_base": p.unidade_base,
                "fator": numero(p.fator),
            }
            for p in listar_pendentes(sessao)
            if termo in normalizar(p.descricao)
        ]
        return pagina(request, sessao, pendentes, busca=busca, salvos=salvos)


@router.post("/produtos")
def salvar_produtos(
    request: Request,
    descricao: Annotated[list[str], Form()],
    unidade: Annotated[list[str], Form()],
    produto: Annotated[list[str], Form()],
    categoria: Annotated[list[str], Form()],
    unidade_base: Annotated[list[str], Form()],
    fator: Annotated[list[str], Form()],
):
    colunas = (descricao, unidade, produto, categoria, unidade_base, fator)
    if len({len(coluna) for coluna in colunas}) != 1:
        raise HTTPException(400)
    linhas = [
        dict(zip(CAMPOS, linha, strict=True)) for linha in zip(*colunas, strict=True)
    ]
    with abrir_sessao() as sessao:
        # Enviar o mesmo formulário duas vezes não repete o que já foi salvo.
        abertos = {(p.descricao, p.unidade) for p in listar_pendentes(sessao)}
        linhas = [li for li in linhas if (li["descricao"], li["unidade"]) in abertos]
        try:
            escolhas = [validar(linha) for linha in linhas if linha["categoria"]]
            if not escolhas and linhas:
                raise PadronizacaoInvalida("Escolha a categoria de pelo menos um item.")
            padronizar(sessao, escolhas)
        except PadronizacaoInvalida as erro:
            return pagina(request, sessao, linhas, erro=str(erro))
    return RedirectResponse(f"/produtos?salvos={len(escolhas)}", status_code=303)


@router.post("/produtos/{apelido_id}/desfazer")
def desfazer_produto(apelido_id: int):
    with abrir_sessao() as sessao:
        apelido = sessao.get(Apelido, apelido_id)
        if apelido is None:
            raise HTTPException(404)
        desfazer(sessao, apelido)
    return RedirectResponse("/produtos", status_code=303)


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
    return Escolha(**linha | {"fator": fator})


def pagina(
    request: Request,
    sessao: Session,
    pendentes: list[dict],
    *,
    busca: str = "",
    salvos: int = 0,
    erro: str | None = None,
):
    grupos = groupby(listar_apelidos(sessao), key=lambda apelido: apelido.produto)
    return templates.TemplateResponse(
        request,
        "produtos.html",
        {
            "pendentes": pendentes[:POR_PAGINA],
            "total": len(pendentes),
            "padronizados": [
                (produto, [(a, numero(a.fator_conversao)) for a in apelidos])
                for produto, apelidos in grupos
            ],
            "produtos": sessao.scalars(select(Produto).order_by(Produto.nome_padrao)),
            "categorias": CATEGORIAS,
            "medidas": UNIDADES_BASE,
            "busca": busca,
            "salvos": salvos,
            "erro": erro,
        },
        status_code=422 if erro else 200,
    )
