"""Site do comparador. Substituirá o Streamlit aos poucos."""

import os
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import Engine
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session

from comparador.banco import (
    BancoIndisponivel,
    conferir_banco,
    criar_engine,
    traduzir_erros,
)
from comparador.busca import ItemPago, listar_precos
from web import acesso

PASTA = Path(__file__).parent
CABECALHOS = {
    "Content-Security-Policy": (
        "default-src 'self'; base-uri 'none'; form-action 'self'; "
        "frame-ancestors 'none'"
    ),
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex, nofollow",
}

# Sem as páginas de documentação automáticas: elas descreveriam o site a qualquer um.
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=PASTA / "static"), name="static")
templates = Jinja2Templates(directory=PASTA / "templates")

# Uma engine por processo, criada só no primeiro uso.
engine_compartilhada = lru_cache(maxsize=1)(criar_engine)


@app.middleware("http")
async def proteger(request: Request, call_next):
    """Exige acesso em tudo, menos no login e nos arquivos de estilo.

    A regra vale por padrão: uma página nova já nasce protegida.
    """
    caminho = request.url.path
    publico = caminho == "/entrar" or caminho.startswith("/static/")
    if publico or acesso.cookie_valido(request.cookies.get(acesso.COOKIE)):
        resposta = await call_next(request)
    else:
        resposta = RedirectResponse("/entrar", status_code=303)
    resposta.headers.update(CABECALHOS)
    if not caminho.startswith("/static/"):
        resposta.headers["Cache-Control"] = "no-store"
    return resposta


@app.get("/entrar")
def mostrar_login(request: Request):
    if acesso.cookie_valido(request.cookies.get(acesso.COOKIE)):
        return RedirectResponse("/", status_code=303)
    return pagina_de_login(request)


@app.post("/entrar")
def entrar(request: Request, chave: Annotated[str, Form()] = ""):
    if not acesso.chave_correta(chave):
        return pagina_de_login(request, erro="Chave incorreta.", status=401)
    resposta = RedirectResponse("/", status_code=303)
    resposta.set_cookie(
        acesso.COOKIE,
        acesso.criar_cookie(),
        max_age=acesso.DURACAO,
        httponly=True,  # o JavaScript da página não consegue ler
        secure=True,  # só trafega por HTTPS
        samesite="lax",  # outros sites não conseguem enviar formulários com ele
    )
    return resposta


@app.post("/sair")
def sair():
    resposta = RedirectResponse("/entrar", status_code=303)
    resposta.delete_cookie(acesso.COOKIE, httponly=True, secure=True, samesite="lax")
    return resposta


def pagina_de_login(request: Request, erro: str | None = None, status: int = 200):
    configurada = acesso.chave_configurada() is not None
    return templates.TemplateResponse(
        request,
        "entrar.html",
        {"erro": erro, "configurada": configurada, "minimo": acesso.TAMANHO_MINIMO},
        status_code=status if configurada else 503,
    )


@app.get("/")
def busca(request: Request):
    """Só a estrutura da página, sem esperar o banco. Os preços vêm em seguida."""
    return templates.TemplateResponse(request, "busca.html")


@app.get("/precos.json")
def precos():
    try:
        with usar_banco() as engine, Session(engine) as sessao:
            itens = listar_precos(sessao)
    except BancoIndisponivel as falha:
        return JSONResponse({"erro": str(falha)}, status_code=503)
    return {"itens": [resumir_item(item) for item in itens]}


def resumir_item(item: ItemPago) -> dict:
    return {
        "id": item.id,
        "nome": item.nome,
        "descricoes": item.descricoes,
        "unidade": item.unidade,
        "padronizado": item.padronizado,
        "busca": item.texto_de_busca,
        "compras": [
            {
                "data": compra.data.isoformat(),
                "loja": compra.loja,
                "preco": round(float(compra.preco), 4),
                "pago": float(compra.pago),
                "embalagem": float(compra.embalagem),
            }
            for compra in item.compras
        ],
    }


@app.get("/velocidade")
def velocidade(request: Request):
    """Mede o site no aparelho e a consulta ao banco."""
    comeco = time.perf_counter()
    total, erro = None, None
    try:
        with usar_banco() as engine:
            total = conferir_banco(engine)
    except BancoIndisponivel as falha:
        erro = str(falha)
    return templates.TemplateResponse(
        request,
        "velocidade.html",
        {
            "total": total,
            "erro": erro,
            "tempo_do_banco": round((time.perf_counter() - comeco) * 1000),
            "regiao_do_site": os.environ.get("VERCEL_REGION", "fora do Vercel"),
            "regiao_do_banco": regiao_do_banco(),
        },
        status_code=503 if erro else 200,
    )


@contextmanager
def usar_banco() -> Iterator[Engine]:
    """Entrega a engine; qualquer falha vira BancoIndisponivel."""
    if not os.environ.get("DATABASE_URL"):
        raise BancoIndisponivel(
            "Banco não configurado: cadastre DATABASE_URL no Vercel."
        )
    try:
        engine = engine_compartilhada()
    except ArgumentError:
        raise BancoIndisponivel("DATABASE_URL está em um formato inválido.") from None
    with traduzir_erros():
        yield engine


def regiao_do_banco() -> str:
    """Extrai só a região do endereço do Neon, sem expor o resto."""
    achado = re.search(
        r"\.([a-z]+-[a-z]+-\d+)\.(?:aws|azure)\.neon\.tech",
        os.environ.get("DATABASE_URL", ""),
    )
    return achado[1] if achado else "não identificada"
