"""Fotos das embalagens: busca no SI5 Global uma vez e guarda no banco."""

import json
import os
import re
from datetime import UTC, datetime, timedelta
from functools import lru_cache

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from comparador.codigos import ConsultaIndisponivel, baixar, ler_codigo
from comparador.modelos import FotoDoProduto

ENDERECO = "https://global.si5.com.br/api/produtos/{}"
# Só baixa fotos do próprio serviço.
ENDERECO_DE_FOTO = re.compile(r"https://[a-z0-9-]+\.si5\.com\.br/[\w./-]+\.webp")
MAIOR_RESPOSTA = 200_000  # bytes; a ficha traz também ingredientes e nutrientes
MAIOR_FOTO = 500_000  # bytes
VALIDADE_SEM_FOTO = timedelta(days=30)  # depois disso, procura de novo


def ler_foto(sessao: Session, codigo: str) -> FotoDoProduto | None:
    """O que já se sabe da foto, ou None se é preciso perguntar ao SI5."""
    salva = sessao.get(FotoDoProduto, ler_codigo(codigo))
    if salva and not salva.imagem:
        if datetime.now(UTC) - salva.buscada_em > VALIDADE_SEM_FOTO:
            return None
    return salva


def guardar_foto(sessao: Session, codigo: str, imagem: bytes | None) -> None:
    """Guarda também que não há foto, para não gastar outra consulta à toa."""
    campos = {"imagem": imagem, "buscada_em": datetime.now(UTC)}
    sessao.execute(
        insert(FotoDoProduto)
        .values(codigo=ler_codigo(codigo), **campos)
        .on_conflict_do_update(index_elements=["codigo"], set_=campos)
    )
    sessao.commit()


def buscar_foto(codigo: str) -> bytes | None:
    """A foto em WebP, ou None se o SI5 não tiver. Só o código é enviado."""
    endereco = _consultar_endereco(ler_codigo(codigo))
    if not endereco:
        return None
    foto = baixar(endereco, MAIOR_FOTO + 1)
    if foto is None or len(foto) > MAIOR_FOTO:
        return None
    return foto if foto[:4] == b"RIFF" and foto[8:12] == b"WEBP" else None


@lru_cache(maxsize=500)  # se só a foto falhar, a nova tentativa não gasta consulta
def _consultar_endereco(codigo: str) -> str:
    chave = os.environ.get("CHAVE_DO_SI5", "").strip()
    if not chave:
        raise ConsultaIndisponivel
    resposta = baixar(ENDERECO.format(codigo), MAIOR_RESPOSTA, chave)
    if resposta is None:  # fora do catálogo
        return ""
    try:
        endereco = json.loads(resposta)["imagem_url"]
    except (ValueError, KeyError, TypeError):  # resposta estranha
        raise ConsultaIndisponivel from None
    if isinstance(endereco, str) and ENDERECO_DE_FOTO.fullmatch(endereco):
        return endereco
    return ""
