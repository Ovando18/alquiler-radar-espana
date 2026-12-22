"""
Preço de referência por m², exibido somente com fonte, link e data.

Os dados ficam em ``data/precos_referencia.json``. Uma cidade só aparece no painel se a
entrada tiver os quatro campos válidos; caso contrário, nada é mostrado.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "precos_referencia.json"


@dataclass(frozen=True)
class Reference:
    city: str
    value_m2: float
    source: str
    url: str
    date: str  # "AAAA-MM" ou "AAAA-MM-DD": mês/dia a que o dado se refere


def _valid_date(text: str) -> bool:
    try:
        date.fromisoformat(text if len(text) == 10 else f"{text}-01")
        return True
    except (ValueError, TypeError):
        return False


def load(path: Path = DATA_FILE) -> dict[str, Reference]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    out: dict[str, Reference] = {}
    for city, item in (raw.get("cidades") or {}).items():
        if not isinstance(item, dict):
            continue
        value, source, url, when = item.get("valor_m2"), item.get("fonte"), item.get("url"), item.get("data")
        if not (isinstance(value, (int, float)) and value > 0):
            continue
        if not (isinstance(source, str) and source.strip()):
            continue
        if not (isinstance(url, str) and url.startswith("https://")):
            continue
        if not (isinstance(when, str) and _valid_date(when)):
            continue
        out[city] = Reference(city, float(value), source.strip(), url, when)
    return out


def for_city(city: str, refs: Optional[dict[str, Reference]] = None) -> Optional[Reference]:
    return (refs if refs is not None else load()).get(city)
