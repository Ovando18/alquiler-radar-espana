"""
Acesso por código individual com data de validade.

Os códigos ficam SOMENTE nos secrets do Streamlit (nunca no repositório), na tabela
``[access_codes]``. Cada entrada é ``CODIGO = { validade = "AAAA-MM-DD", nome = "..." }``
(``nome`` é opcional). O código vale até o fim do dia da validade, no horário de Madri.
"""

from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Mapping, Optional
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Madrid")


@dataclass(frozen=True)
class CodeEntry:
    code: str
    expires: date
    label: str = ""


@dataclass(frozen=True)
class AccessResult:
    ok: bool
    reason: str = ""          # "ok" | "vazio" | "invalido" | "expirado" | "sem-config"
    label: str = ""
    expires: Optional[date] = None


def normalize(code: str) -> str:
    return "".join(str(code).split()).upper()


def _to_date(value: Any) -> Optional[date]:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        return None


def parse_codes(raw: Optional[Mapping[str, Any]]) -> list[CodeEntry]:
    """Lê a tabela de secrets; entradas malformadas são ignoradas (nunca liberam acesso)."""
    entries: list[CodeEntry] = []
    for code, value in (raw or {}).items():
        if isinstance(value, Mapping):
            expires, label = _to_date(value.get("validade")), str(value.get("nome", ""))
        else:
            expires, label = _to_date(value), ""
        if expires and normalize(code):
            entries.append(CodeEntry(normalize(code), expires, label))
    return entries


def today_madrid() -> date:
    return datetime.now(TZ).date()


def check_code(code: str, entries: list[CodeEntry], today: Optional[date] = None) -> AccessResult:
    if not entries:
        return AccessResult(False, "sem-config")
    typed = normalize(code)
    if not typed:
        return AccessResult(False, "vazio")
    today = today or today_madrid()
    match: Optional[CodeEntry] = None
    for entry in entries:  # percorre todos, em tempo constante por comparação
        if hmac.compare_digest(entry.code.encode(), typed.encode()):
            match = entry
    if match is None:
        return AccessResult(False, "invalido")
    if today > match.expires:
        return AccessResult(False, "expirado", match.label, match.expires)
    return AccessResult(True, "ok", match.label, match.expires)
