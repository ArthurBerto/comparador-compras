"""Códigos de barras: consultar o nome e a foto, e ligar o código a um item."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Form
from fastapi.responses import JSONResponse, Response

from comparador.codigos import (
    CodigoInvalido,
    ConsultaIndisponivel,
    baixar_foto,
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
    # A página pede a foto por /fotos, e não no endereço de fora.
    return {
        "produto": asdict(produto) | {"foto": bool(produto.foto)} if produto else None
    }


@router.get("/fotos/{codigo}")
def mostrar_foto(codigo: str):
    """A foto passa por aqui: o aparelho não fala com outro site."""
    try:
        foto = baixar_foto(codigo)
    except CodigoInvalido:
        return Response(status_code=422)
    except ConsultaIndisponivel:
        return Response(status_code=502)
    if foto is None:
        return Response(status_code=404)
    return Response(foto, media_type="image/jpeg")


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
