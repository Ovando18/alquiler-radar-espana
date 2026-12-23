"""
Captura de anúncios pelo navegador da própria pessoa.

O botão "Capturar anúncios" (um favorito do navegador, ver `capturar.js`) lê a página de
resultados que a pessoa abriu no portal e copia os anúncios para a área de transferência.
Aqui o painel lê esse texto colado, valida e transforma em itens da "Minha lista".
O servidor do painel não acessa os portais.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from urllib.parse import quote, urlparse

from .shortlist import Item, detect_portal

MARK = "ALQUILERRADAR1:"
MAX_TEXT = 1_000_000
MAX_ITEMS = 300
JS_FILE = Path(__file__).with_name("capturar.js")


def bookmarklet_url() -> str:
    """O conteúdo de capturar.js compactado numa URL javascript: para o favorito."""
    src = JS_FILE.read_text(encoding="utf-8")
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = " ".join(line.strip() for line in src.splitlines() if line.strip())
    return "javascript:" + quote(src, safe="(){}[];,:=!&|?+-*/<>'.~^$")


@dataclass
class CaptureResult:
    items: list[Item] = field(default_factory=list)
    portal: Optional[str] = None
    source: str = ""
    errors: list[str] = field(default_factory=list)
    skipped_foreign: int = 0
    skipped_invalid: int = 0


def _num(value, cast) -> Optional[float]:
    try:
        n = cast(value)
    except (TypeError, ValueError):
        return None
    return n if n and n > 0 else None


def parse(text: str, contract: str) -> CaptureResult:
    res = CaptureResult()
    text = (text or "").strip()
    if not text:
        res.errors.append("Nada foi colado.")
        return res
    if len(text) > MAX_TEXT:
        res.errors.append("O texto colado é grande demais.")
        return res
    if not text.startswith(MARK):
        res.errors.append("Isto não parece uma captura do AlquilerRadar. Clique em \"Capturar anúncios\" "
                          "na página de resultados do portal e cole aqui logo em seguida.")
        return res
    try:
        data = json.loads(text[len(MARK):])
        raw_items = data["items"]
        assert isinstance(raw_items, list)
    except (ValueError, KeyError, TypeError, AssertionError):
        res.errors.append("A captura colada está incompleta ou corrompida. Capture de novo.")
        return res

    res.source = str(data.get("src") or "")
    res.portal = detect_portal(res.source)
    if res.portal is None:
        res.errors.append("A captura não veio de um dos portais conhecidos. Por segurança, ela não foi importada.")
        return res

    seen: set[str] = set()
    for raw in raw_items[:MAX_ITEMS]:
        if not isinstance(raw, dict):
            res.skipped_invalid += 1
            continue
        url = str(raw.get("u") or "").strip()
        price = _num(raw.get("p"), float)
        parts = urlparse(url)
        if parts.scheme != "https" or not price or url in seen:
            res.skipped_invalid += 1
            continue
        if detect_portal(url) != res.portal:   # só links do mesmo portal da página capturada
            res.skipped_foreign += 1
            continue
        seen.add(url)
        rooms = raw.get("r")
        res.items.append(Item(
            url=url, price=price,
            size_m2=_num(raw.get("m"), float),
            bedrooms=int(rooms) if isinstance(rooms, (int, float)) and 0 <= rooms < 30 else None,
            bathrooms=int(_num(raw.get("b"), int)) if _num(raw.get("b"), int) else None,
            title=str(raw.get("t") or "")[:140],
            contract=contract,
        ))
    res.skipped_invalid += max(0, len(raw_items) - MAX_ITEMS)
    if not res.items and not res.errors:
        res.errors.append("Nenhum anúncio válido na captura.")
    return res


def outside_filters(item: Item, price_min: float, price_max: float, bedrooms: tuple[int, ...]) -> bool:
    """True se o anúncio está claramente fora da faixa de preço ou dos quartos escolhidos."""
    if item.price < price_min or item.price > price_max:
        return True
    if bedrooms and item.bedrooms is not None:
        wanted = set(bedrooms)
        n = min(item.bedrooms, 4)
        return n not in wanted
    return False
