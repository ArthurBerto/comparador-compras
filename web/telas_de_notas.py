"""Importar, listar, corrigir e excluir notas."""

import re
from datetime import date
from itertools import groupby
from typing import Annotated

from fastapi import APIRouter, Body, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from comparador.formato import dinheiro, ler_numero, normalizar, numero
from comparador.modelos import Apelido, Loja, Nota, Produto
from comparador.nfce import ItemLido, NotaInvalida, NotaLida, chave_valida, ler_arquivo
from comparador.notas import (
    TIPOS_DE_LOJA,
    NotaDuplicada,
    abater_desconto,
    conferir,
    conferir_salva,
    editar_nota,
    excluir_nota,
    importar_nota,
    listar_descricoes,
    listar_notas,
    salvar_nota,
    usar_descricoes_conhecidas,
)
from web import acesso
from web.comum import abrir_sessao, templates

router = APIRouter()

CAMPOS = ("descricao", "quantidade", "unidade", "preco_unitario", "valor_total")
UNIDADES = ("KG", "UN", "L", "PCT", "BDJ", "CX", "DZ")  # ao digitar uma nota
CORES = {  # do ícone de cada tipo de loja
    "supermercado": "amarelo",
    "acougue": "coral",
    "hortifruti": "verde",
    "outro": "roxo",
}


def importar(conteudo: bytes | str) -> dict:
    """Lê e salva uma nota. O resultado serve à tela e ao atalho do iPhone."""
    try:
        lida, origem = ler_arquivo(conteudo)
    except NotaInvalida as erro:
        return {"situacao": "erro", "mensagem": str(erro)}

    with abrir_sessao() as sessao:
        try:
            pendentes = importar_nota(sessao, lida, origem)
            nota = sessao.scalar(
                select(Nota).where(Nota.chave_acesso == lida.chave_acesso)
            )
        except NotaDuplicada as repetida:
            pendentes, nota = None, repetida.nota
        resumo = (
            f"{nota.loja.nome}, {nota.data_emissao:%d/%m/%Y}, "
            f"{dinheiro(nota.valor_total)}"
        )
        endereco = f"/notas/{nota.id}"
        if pendentes is None:
            return {
                "situacao": "repetida",
                "mensagem": f"Esta nota já estava salva: {resumo}.",
                "endereco": endereco,
            }
        avisos = conferir_salva(nota)
        mensagem = f"Nota salva: {resumo}, {contar(len(nota.itens), 'item', 'itens')}."
        if pendentes:
            mensagem += f" {contar(pendentes, 'item', 'itens')} sem padronizar."
        return {
            "situacao": "conferir" if avisos else "salva",
            "mensagem": mensagem,
            "avisos": avisos,
            "endereco": endereco,
        }


def contar(total: int, singular: str, plural: str) -> str:
    return f"{total} {singular if total == 1 else plural}"


@router.get("/importar")
def mostrar_importacao(request: Request):
    return templates.TemplateResponse(
        request,
        "importar.html",
        {
            "endereco_de_envio": f"https://{request.url.netloc}/api/notas",
            "chave_de_envio": acesso.chave_de_envio(),
        },
    )


@router.post("/importar")
def receber_arquivo(arquivo: UploadFile):
    return importar(arquivo.file.read())


@router.post("/api/notas", response_class=PlainTextResponse)
def receber_do_atalho(dados: Annotated[dict, Body()]):
    """Recebe a página aberta no Safari. Responde em texto, que o iPhone mostra."""
    # O corretor do iPhone troca "pagina" por "Página": os dois nomes valem.
    campos = {normalizar(nome): str(valor) for nome, valor in dados.items()}
    if not acesso.envio_autorizado(campos.get("chave", "")):
        return PlainTextResponse(
            "Chave de envio incorreta. Copie de novo na tela Importar.", 401
        )
    pagina = campos.get("pagina", "")
    if problema := diagnosticar(pagina, list(dados)):
        return PlainTextResponse(problema, 422)
    # Como texto, e não bytes: a codificação declarada na página já não vale aqui.
    resultado = importar(pagina)
    linhas = [resultado["mensagem"], *resultado.get("avisos", [])]
    if resultado["situacao"] == "conferir":
        linhas.append("Confira a nota no site.")
    return PlainTextResponse(
        "\n".join(linhas), 422 if resultado["situacao"] == "erro" else 200
    )


def diagnosticar(pagina: str, nomes: list[str]) -> str | None:
    """Explica o que ajustar no atalho quando a página da nota não chegou."""
    if not pagina.strip():
        return (
            "O atalho não enviou a página. Em Obter Conteúdo da URL, confira o campo "
            f"pagina. Campos recebidos: {', '.join(nomes)[:100]}."
        )
    if "Chave de acesso" in pagina:
        return None
    if "<html" not in pagina.lower():
        return (
            f"O atalho enviou só um texto de {len(pagina)} caracteres, e não a página. "
            "Na ação do JavaScript, apague o exemplo e cole o código da tela Importar. "
            "No campo pagina, escolha o Resultado do JavaScript."
        )
    return (
        "A página chegou, mas sem a nota. Resolva o captcha, espere a lista de itens "
        "aparecer e envie de novo."
    )


@router.get("/notas")
def mostrar_notas(request: Request, situacao: str = ""):
    with abrir_sessao() as sessao:
        linhas = [
            (nota, conferir_salva(nota), contar_pendentes(nota))
            for nota in listar_notas(sessao)
        ]
        meses = agrupar_por_mes(linhas)
        conferir = [linha for linha in linhas if linha[1]]
        padronizar = [linha for linha in linhas if linha[2]]
        filtradas = {"conferir": conferir, "padronizar": padronizar}
        dados = {
            "total": len(linhas),
            "para_conferir": len(conferir),
            "para_padronizar": len(padronizar),
            "situacao": situacao if situacao in filtradas else "",
            "grupos": agrupar_por_mes(filtradas.get(situacao, linhas)),
            "cores": CORES,
        }
        if meses:
            dados["ultimo_mes"], dados["gasto_do_mes"], _ = meses[0]
        return templates.TemplateResponse(request, "notas.html", dados)


def contar_pendentes(nota: Nota) -> int:
    return sum(item.apelido_id is None for item in nota.itens)


def agrupar_por_mes(linhas: list[tuple]) -> list[tuple]:
    """Mês, total pago nele e suas notas. Conta com as notas em ordem de data."""
    grupos = groupby(linhas, key=lambda linha: linha[0].data_emissao.replace(day=1))
    return [
        (mes, sum(nota.valor_total for nota, *_ in notas), notas)
        for mes, notas in ((mes, list(grupo)) for mes, grupo in grupos)
    ]


@router.get("/notas/nova")
def mostrar_digitacao(request: Request):
    with abrir_sessao() as sessao:
        return templates.TemplateResponse(
            request,
            "digitar.html",
            {
                "tipos": TIPOS_DE_LOJA,
                "unidades": UNIDADES,
                "lojas": list(sessao.scalars(select(Loja).order_by(Loja.nome))),
                "descricoes": listar_descricoes(sessao),
            },
        )


class ItemDigitado(BaseModel):
    descricao: str
    quantidade: str
    unidade: str
    preco_unitario: str
    valor_total: str


class NotaDigitada(BaseModel):
    loja_nome: str
    loja_tipo: str
    data: str
    valor_total: str
    desconto: str
    chave: str
    itens: list[ItemDigitado]


@router.post("/notas")
def salvar_digitada(digitada: NotaDigitada):
    """Responde em JSON: a tela mantém o que foi digitado quando algo falta."""
    try:
        nota, valores = ler_digitada(digitada)
    except ValueError as erro:
        return JSONResponse({"erro": str(erro)}, 422)
    with abrir_sessao() as sessao:
        valores["itens"] = usar_descricoes_conhecidas(sessao, valores["itens"])
        try:
            salvar_nota(sessao, nota, origem="digitada", **valores)
        except NotaDuplicada as repetida:
            salva = repetida.nota
            return JSONResponse(
                {
                    "erro": f"Esta nota já está salva: {salva.loja.nome}, "
                    f"{salva.data_emissao:%d/%m/%Y}, {dinheiro(salva.valor_total)}."
                },
                409,
            )
        # A que acabou de entrar é a de maior número.
        nova = sessao.scalar(select(Nota.id).order_by(Nota.id.desc()).limit(1))
        return {"endereco": f"/notas/{nova}?salva=1"}


def ler_digitada(digitada: NotaDigitada) -> tuple[NotaLida, dict]:
    """Confere tudo antes de salvar. ValueError traz a mensagem para a tela."""
    if not digitada.itens:
        raise ValueError("Informe pelo menos um item.")
    valores = validar(
        digitada.loja_nome,
        digitada.loja_tipo,
        digitada.desconto or "0",
        [item.model_dump() for item in digitada.itens],
    )
    try:
        data = date.fromisoformat(digitada.data)
    except ValueError:
        raise ValueError("Informe a data da compra.") from None
    if data > date.today():
        raise ValueError("A data da compra está no futuro.")
    chave = re.sub(r"[\W_]", "", digitada.chave).upper() or None
    if chave and not chave_valida(chave):
        raise ValueError("A chave de acesso não confere: revise os 44 números.")
    if chave and chave[2:6] != f"{data:%y%m}":
        raise ValueError("A chave de acesso é de outro mês: confira a data.")
    total = ler_numero(digitada.valor_total) if digitada.valor_total.strip() else 0
    if not total:
        raise ValueError("Informe o total pago.")
    total = abater_desconto(valores["itens"], valores["desconto"], total)
    # Quem digita está com o papel na mão: melhor acertar agora.
    if avisos := conferir(valores["itens"], valores["desconto"], total):
        raise ValueError(" ".join(avisos))
    nota = NotaLida(
        chave_acesso=chave,
        cnpj=chave[6:20] if chave else None,
        loja_nome=valores["loja_nome"],
        data_emissao=data,
        valor_total=total,
        itens=valores["itens"],
    )
    return nota, valores


@router.get("/notas/{nota_id}")
def mostrar_nota(request: Request, nota_id: int, salva: bool = False):
    with abrir_sessao() as sessao:
        nota = buscar_nota(sessao, nota_id)
        digitado = {
            "loja_nome": nota.loja.nome,
            "loja_tipo": nota.loja.tipo,
            "desconto": numero(nota.desconto, 2),
            "itens": [
                {
                    "descricao": linha.descricao_original,
                    "quantidade": numero(linha.quantidade),
                    "unidade": linha.unidade,
                    "preco_unitario": numero(linha.preco_unitario, 2),
                    "valor_total": numero(linha.valor_total, 2),
                }
                for linha in nota.itens
            ],
        }
        return pagina_da_nota(request, sessao, nota, digitado, salva=salva)


@router.post("/notas/{nota_id}")
def corrigir_nota(
    request: Request,
    nota_id: int,
    loja_tipo: Annotated[str, Form()],
    descricao: Annotated[list[str], Form()],
    quantidade: Annotated[list[str], Form()],
    unidade: Annotated[list[str], Form()],
    preco_unitario: Annotated[list[str], Form()],
    valor_total: Annotated[list[str], Form()],
    loja_nome: Annotated[str, Form()] = "",
    desconto: Annotated[str, Form()] = "",
):
    colunas = (descricao, quantidade, unidade, preco_unitario, valor_total)
    with abrir_sessao() as sessao:
        nota = buscar_nota(sessao, nota_id)
        if {len(coluna) for coluna in colunas} != {len(nota.itens)}:
            raise HTTPException(400)
        itens = [
            dict(zip(CAMPOS, linha, strict=True))
            for linha in zip(*colunas, strict=True)
        ]
        try:
            valores = validar(loja_nome, loja_tipo, desconto, itens)
        except ValueError as erro:
            digitado = {
                "loja_nome": loja_nome,
                "loja_tipo": loja_tipo,
                "desconto": desconto,
                "itens": itens,
            }
            return pagina_da_nota(request, sessao, nota, digitado, erro=str(erro))
        editar_nota(sessao, nota, **valores)
    return RedirectResponse(f"/notas/{nota_id}?salva=1", status_code=303)


@router.post("/notas/{nota_id}/excluir")
def apagar_nota(nota_id: int):
    with abrir_sessao() as sessao:
        excluir_nota(sessao, buscar_nota(sessao, nota_id))
    return RedirectResponse("/notas", status_code=303)


def buscar_nota(sessao: Session, nota_id: int) -> Nota:
    nota = sessao.get(Nota, nota_id)
    if nota is None:
        raise HTTPException(404)
    return nota


def validar(loja_nome: str, loja_tipo: str, desconto: str, itens: list[dict]) -> dict:
    """Converte o que foi digitado. ValueError traz a mensagem para a tela."""
    if not loja_nome.strip() or loja_tipo not in TIPOS_DE_LOJA:
        raise ValueError("Informe o nome e o tipo da loja.")
    lidos = []
    for posicao, item in enumerate(itens, start=1):
        if not item["descricao"].strip() or not item["unidade"].strip():
            raise ValueError(f"Item {posicao}: informe a descrição e a unidade.")
        numeros = {
            campo: ler_numero(item[campo])
            for campo in ("quantidade", "preco_unitario", "valor_total")
        }
        if not numeros["quantidade"]:
            raise ValueError(f"Item {posicao}: a quantidade deve ser maior que zero.")
        lidos.append(ItemLido(**item | numeros))
    return {
        "loja_nome": loja_nome.strip(),
        "loja_tipo": loja_tipo,
        "desconto": ler_numero(desconto),
        "itens": lidos,
    }


def pagina_da_nota(
    request: Request,
    sessao: Session,
    nota: Nota,
    digitado: dict,
    *,
    erro: str | None = None,
    salva: bool = False,
):
    ligados = {item.apelido_id for item in nota.itens}
    apelidos = sessao.scalars(
        select(Apelido)
        .where(Apelido.id.in_(ligados))
        .options(joinedload(Apelido.produto).joinedload(Produto.categoria))
    )
    return templates.TemplateResponse(
        request,
        "nota.html",
        {
            "nota": nota,
            "apelidos": {apelido.id: apelido for apelido in apelidos},
            "pendentes": contar_pendentes(nota),
            "cores": CORES,
            "digitado": digitado,
            "tipos": TIPOS_DE_LOJA,
            "avisos": [] if erro else conferir_salva(nota),
            "erro": erro,
            "salva": salva,
        },
        status_code=422 if erro else 200,
    )
