"""Códigos de barras: consultar o nome e a foto, e ligar o código a um item."""

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Form
from fastapi.responses import JSONResponse, Response

from comparador.codigos import (
    CodigoInvalido,
    ConsultaIndisponivel,
    consultar,
    ligar_codigo,
)
from comparador.fotos import buscar_foto, guardar_foto, ler_foto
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


@router.get("/fotos/{codigo}")
def mostrar_foto(codigo: str):
    """A foto passa por aqui: o aparelho não fala com outro site."""
    try:
        with abrir_sessao() as sessao:
            salva = ler_foto(sessao, codigo)
            foto = salva.imagem if salva else None
        if salva is None:  # sem prender o banco enquanto o SI5 responde
            foto = buscar_foto(codigo)
            with abrir_sessao() as sessao:
                guardar_foto(sessao, codigo, foto)
    except CodigoInvalido:
        return Response(status_code=422)
    except ConsultaIndisponivel:  # também sem chave ou sem consultas no dia
        return Response(status_code=502)
    if foto is None:
        return Response(status_code=404)
    return Response(foto, media_type="image/webp")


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
