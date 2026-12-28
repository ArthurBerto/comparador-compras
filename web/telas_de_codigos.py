"""Códigos de barras: consultar o nome do produto e ligar o código a um item."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Form
from fastapi.responses import JSONResponse

from comparador.codigos import (
    CodigoInvalido,
    ConsultaIndisponivel,
    consultar,
    ligar_codigo,
)
from web.comum import abrir_sessao

router = APIRouter()


@router.get("/codigos/{codigo}")
def consultar_codigo(codigo: str):
    try:
        produto = consultar(codigo)
    except CodigoInvalido as erro:
        return JSONResponse({"erro": str(erro)}, status_code=422)
    except ConsultaIndisponivel:
        return JSONResponse(
            {"erro": "O Open Food Facts não respondeu."}, status_code=502
        )
    return {"produto": asdict(produto) if produto else None}


@router.post("/codigos")
def salvar_codigo(
    codigo: Annotated[str, Form()],
    descricao: Annotated[str, Form()],
    unidade: Annotated[str, Form()],
):
    with abrir_sessao() as sessao:
        try:
            ligar_codigo(sessao, codigo, descricao, unidade)
        except CodigoInvalido as erro:
            return JSONResponse({"erro": str(erro)}, status_code=422)
    return {"salvo": True}
