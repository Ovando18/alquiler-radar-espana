"""
Download de uma página de busca de portal, para o teste de coleta.

Restrito aos hosts em ALLOWED_HOSTS (hoje só Pisos.com): o painel não vira um
"baixador de qualquer URL". Conexão direta, sem proxy pago.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

ALLOWED_HOSTS = {"www.pisos.com", "pisos.com"}
MAX_BYTES = 5_000_000
TIMEOUT = 20.0

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9,pt-BR;q=0.8",
}

BLOCK_MARKERS = ("captcha", "datadome", "access denied", "acceso denegado", "are you a robot",
                 "cf-chl", "challenge-platform", "pardon our interruption")


@dataclass
class FetchResult:
    ok: bool
    url: str
    status: int = 0
    html: str = ""
    seconds: float = 0.0
    problem: str = ""  # explicação em português quando ok=False


def check_url(url: str) -> str:
    """'' se a URL é aceita; senão, o motivo."""
    parts = urlparse(url.strip())
    if parts.scheme != "https":
        return "O link deve começar com https://"
    if parts.hostname not in ALLOWED_HOSTS:
        return "Por enquanto o teste aceita só links do Pisos.com (www.pisos.com)."
    return ""


def looks_blocked(status: int, html: str) -> str:
    if status in (401, 403, 429, 503):
        return f"O portal recusou o acesso (HTTP {status}). Provável bloqueio anti-robô."
    head = html[:8000].lower()
    for marker in BLOCK_MARKERS:
        if marker in head:
            return f"A página recebida é um desafio anti-robô (contém \"{marker}\"), não a busca."
    if len(html) < 1000:
        return "A página recebida veio quase vazia."
    return ""


def fetch(url: str) -> FetchResult:
    problem = check_url(url)
    if problem:
        return FetchResult(False, url, problem=problem)
    t0 = time.perf_counter()
    try:
        with httpx.Client(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True) as client:
            r = client.get(url.strip())
    except httpx.TimeoutException:
        return FetchResult(False, url, seconds=time.perf_counter() - t0,
                           problem=f"O portal não respondeu em {TIMEOUT:.0f} segundos.")
    except httpx.HTTPError as exc:
        return FetchResult(False, url, seconds=time.perf_counter() - t0,
                           problem=f"Falha de conexão: {type(exc).__name__}.")
    seconds = time.perf_counter() - t0
    final = str(r.url)
    if urlparse(final).hostname not in ALLOWED_HOSTS:
        return FetchResult(False, final, r.status_code, seconds=seconds,
                           problem="O portal redirecionou para outro site.")
    html = r.text[:MAX_BYTES]
    problem = looks_blocked(r.status_code, html)
    if not problem and r.status_code >= 400:
        problem = f"O portal respondeu com erro HTTP {r.status_code}."
    return FetchResult(not problem, final, r.status_code, html, seconds, problem)
