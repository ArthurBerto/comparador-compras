"""Site do comparador. Substituirá o Streamlit aos poucos."""

import os
import re
import time
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import ArgumentError

from comparador.banco import BancoIndisponivel, conferir_banco, criar_engine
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
def inicio(request: Request):
    """Página provisória: mede o site no Vercel antes de construir a busca."""
    inicio_da_consulta = time.perf_counter()
    total, erro = None, None
    if not os.environ.get("DATABASE_URL"):
        erro = "Banco não configurado: cadastre DATABASE_URL no Vercel."
    else:
        try:
            total = conferir_banco(engine_compartilhada())
        except BancoIndisponivel as falha:
            erro = str(falha)
        except ArgumentError:
            erro = "DATABASE_URL está em um formato inválido."
    return templates.TemplateResponse(
        request,
        "inicio.html",
        {
            "total": total,
            "erro": erro,
            "tempo_do_banco": round((time.perf_counter() - inicio_da_consulta) * 1000),
            "regiao_do_site": os.environ.get("VERCEL_REGION", "fora do Vercel"),
            "regiao_do_banco": regiao_do_banco(),
        },
        status_code=503 if erro else 200,
    )


def regiao_do_banco() -> str:
    """Extrai só a região do endereço do Neon, sem expor o resto."""
    achado = re.search(
        r"\.([a-z]+-[a-z]+-\d+)\.(?:aws|azure)\.neon\.tech",
        os.environ.get("DATABASE_URL", ""),
    )
    return achado[1] if achado else "não identificada"
