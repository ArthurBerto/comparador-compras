"""Acesso por uma chave única, guardada na variável CHAVE_DE_ACESSO.

O aparelho não guarda a chave: recebe um cookie com a validade e uma assinatura
que só o servidor sabe calcular. Trocar a chave desconecta todos os aparelhos.
"""

import hashlib
import hmac
import os
import time

COOKIE = "acesso"
DURACAO = 180 * 24 * 60 * 60  # 180 dias, em segundos
TAMANHO_MINIMO = 32


def chave_configurada() -> str | None:
    """Devolve a chave, ou None se ela faltar ou for curta demais."""
    chave = os.environ.get("CHAVE_DE_ACESSO", "").strip()
    return chave if len(chave) >= TAMANHO_MINIMO else None


def chave_correta(digitada: str) -> bool:
    chave = chave_configurada()
    # compare_digest leva o mesmo tempo com qualquer erro, sem dar pistas.
    return chave is not None and hmac.compare_digest(
        digitada.strip().encode(), chave.encode()
    )


def chave_de_envio() -> str:
    """Chave do atalho do iPhone. Só permite enviar notas, não ver nada do site."""
    return _assinar(chave_configurada() or "", "envio-de-notas")


def envio_autorizado(digitada: str) -> bool:
    return chave_configurada() is not None and hmac.compare_digest(
        digitada.strip().encode(), chave_de_envio().encode()
    )


def _assinar(chave: str, validade: str) -> str:
    return hmac.new(
        chave.encode(), f"{COOKIE}:{validade}".encode(), hashlib.sha256
    ).hexdigest()


def criar_cookie() -> str:
    chave = chave_configurada()
    if chave is None:
        raise RuntimeError("CHAVE_DE_ACESSO não configurada")
    validade = str(int(time.time()) + DURACAO)
    return f"{validade}.{_assinar(chave, validade)}"


def cookie_valido(cookie: str | None) -> bool:
    chave = chave_configurada()
    if chave is None or not cookie:
        return False
    validade, _, assinatura = cookie.partition(".")
    if not hmac.compare_digest(assinatura.encode(), _assinar(chave, validade).encode()):
        return False
    # Só chega aqui um valor assinado por criar_cookie, portanto numérico.
    return int(validade) > time.time()
