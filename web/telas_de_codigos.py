"""Códigos de barras: consultar o nome e a foto, e ligar o código a um item."""

from dataclasses import asdict
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Form
from fastapi.responses import JSONResponse, Response

from comparador.codigos import (
    CodigoInvalido,
    ConsultaIndisponivel,
    consultar,
    ligar_ao_tipo,
    ligar_codigo,
)
from comparador.fotos import baixar_foto, consultar_ficha, guardar_foto, ler_foto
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


@router.get("/fichas/{codigo}")
def mostrar_ficha(codigo: str):
    """O nome que veio com a foto. Só lê o banco: não gasta consulta."""
    try:
        with abrir_sessao() as sessao:
            salva = ler_foto(sessao, codigo)
            if salva is None or not salva.nome:
                return {"produto": None}
            nome, marca = salva.nome, salva.marca or ""
    except CodigoInvalido as erro:
        return JSONResponse({"erro": str(erro)}, status_code=422)
    # O SI5 informa o peso sem a medida; o tamanho é lido do nome.
    return {"produto": {"nome": nome, "marca": marca, "tamanho": ""}}


@router.get("/fotos/{codigo}")
def mostrar_foto(codigo: str):
    """A foto passa por aqui: o aparelho não fala com outro site."""
    try:
        with abrir_sessao() as sessao:
            salva = ler_foto(sessao, codigo)
            foto = salva.imagem if salva else None
            tem_ficha = salva is not None and salva.nome is not None
        if not tem_ficha:  # sem prender o banco enquanto o SI5 responde
            try:
                ficha = consultar_ficha(codigo)
                foto = foto or baixar_foto(ficha)
            except ConsultaIndisponivel:
                if salva is None:
                    raise
                # Falta só o nome: a foto guardada continua valendo.
            else:
                with abrir_sessao() as sessao:
                    guardar_foto(sessao, codigo, ficha, foto)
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


@router.post("/codigos/tipo")
def salvar_codigo_novo(
    codigo: Annotated[str, Form()],
    produto: Annotated[int, Form(ge=1, lt=2**31)],
    marca: Annotated[str, Form(max_length=60)],
    tamanho: Annotated[
        Decimal, Form(gt=0, lt=1_000_000, max_digits=12, decimal_places=6)
    ],
):
    """Um código nunca comprado: o tipo, a marca e o tamanho, na medida do tipo."""
    with abrir_sessao() as sessao:
        try:
            ligar_ao_tipo(sessao, codigo, produto, marca, tamanho)
        except CodigoInvalido as erro:
            return JSONResponse({"erro": str(erro)}, status_code=422)
    return {"salvo": True}
