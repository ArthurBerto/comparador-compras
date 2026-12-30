"""Site do comparador de compras."""

import hashlib
import mimetypes
import os
import re
import time
from typing import Annotated

from fastapi import FastAPI, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from comparador.banco import BancoIndisponivel, conferir_banco
from comparador.busca import ItemPago, listar_precos
from comparador.codigos import listar_codigos
from web import (
    acesso,
    telas_de_codigos,
    telas_de_meses,
    telas_de_notas,
    telas_de_produtos,
)
from web.comum import PASTA, abrir_sessao, templates, usar_banco

# Guardados no aparelho para abrir sem internet. Os ícones PNG só servem à instalação.
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("application/wasm", ".wasm")
ARQUIVOS_DO_APARELHO = [
    "/",
    "/sem-internet",
    *(
        f"/static/{arquivo.name}"
        for arquivo in sorted((PASTA / "static").iterdir())
        if arquivo.is_file() and arquivo.suffix not in (".png", ".txt")
    ),
]
# O leitor de códigos tem quase 1 MB. Fica guardado à parte, com a versão no nome da
# pasta, para não ser baixado de novo a cada mudança do site.
LEITOR = "zxing-3.1.9"
ARQUIVOS_DO_LEITOR = [
    f"/static/{LEITOR}/{nome}"
    for nome in ("share.js", "reader/index.js", "reader/zxing_reader.wasm")
]
# Muda sempre que uma página, um script ou um estilo muda.
VERSAO_DO_SITE = hashlib.sha256(
    b"".join(
        arquivo.read_bytes()
        for pasta in ("static", "templates")
        for arquivo in sorted((PASTA / pasta).iterdir())
        if arquivo.is_file()
    )
).hexdigest()[:12]

# O atalho do iPhone não tem o cookie: /api/notas confere a chave de envio.
# O navegador não aceita um desvio para o login em /sw.js, que não tem dados.
SEM_LOGIN = ("/entrar", "/api/notas", "/sw.js")

CABECALHOS = {
    "Content-Security-Policy": (
        # wasm-unsafe-eval só libera WebAssembly, usado pelo leitor de códigos.
        "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; "
        "base-uri 'none'; form-action 'self'; "
        "frame-ancestors 'none'"
    ),
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex, nofollow",
}

# Sem as páginas de documentação automáticas: elas descreveriam o site a qualquer um.
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=PASTA / "static"), name="static")
for telas in (telas_de_notas, telas_de_produtos, telas_de_meses, telas_de_codigos):
    app.include_router(telas.router)


@app.middleware("http")
async def proteger(request: Request, call_next):
    """Exige acesso em tudo, menos no login e nos arquivos de estilo.

    A regra vale por padrão: uma página nova já nasce protegida.
    """
    caminho = request.url.path
    publico = caminho in SEM_LOGIN or caminho.startswith("/static/")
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


@app.get("/sem-internet")
def sem_internet(request: Request):
    """Guardada no aparelho e mostrada quando uma tela não abre."""
    return templates.TemplateResponse(request, "sem_internet.html")


@app.get("/sw.js")
def service_worker(request: Request):
    """Fica na raiz porque só controla os endereços abaixo de onde está."""
    return templates.TemplateResponse(
        request,
        "sw.js",
        {
            "versao": VERSAO_DO_SITE,
            "arquivos": ARQUIVOS_DO_APARELHO,
            "leitor": LEITOR,
            "arquivos_do_leitor": ARQUIVOS_DO_LEITOR,
        },
        media_type="text/javascript",
    )


@app.get("/precos.json")
def precos():
    with abrir_sessao() as sessao:
        return {
            "itens": [resumir_item(item) for item in listar_precos(sessao)],
            "codigos": listar_codigos(sessao),
        }


@app.exception_handler(BancoIndisponivel)
def avisar_banco_indisponivel(request: Request, falha: BancoIndisponivel):
    """Uma página para quem navega; JSON para os scripts da página."""
    if "text/html" in request.headers.get("accept", ""):
        return templates.TemplateResponse(
            request, "erro.html", {"erro": str(falha)}, status_code=503
        )
    return JSONResponse({"erro": str(falha)}, status_code=503)


def resumir_item(item: ItemPago) -> dict:
    return {
        "id": item.id,
        "nome": item.nome,
        "categoria": item.categoria,
        "descricoes": item.descricoes,
        "unidade": item.unidade,
        "padronizado": item.padronizado,
        "busca": item.texto_de_busca,
        "compras": [
            {
                "data": compra.data.isoformat(),
                "loja": compra.loja,
                "preco": round(float(compra.preco), 6),
                "pago": float(compra.pago),
                "embalagem": float(compra.embalagem),
                "marca": compra.marca,
                "descricao": compra.descricao,
                "vendido": compra.unidade,
                "quantidade": float(compra.quantidade),
                "total": float(compra.total),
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


def regiao_do_banco() -> str:
    """Extrai só a região do endereço do Neon, sem expor o resto."""
    achado = re.search(
        r"\.([a-z]+-[a-z]+-\d+)\.(?:aws|azure)\.neon\.tech",
        os.environ.get("DATABASE_URL", ""),
    )
    return achado[1] if achado else "não identificada"
