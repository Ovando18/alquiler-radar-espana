"""
Leitura dos anúncios de uma página de busca, SEM supor a estrutura do portal.

Duas estratégias genéricas, nesta ordem:
1. Dados estruturados schema.org (JSON-LD) que muitos portais publicam.
2. Heurística: links para o mesmo site cujo bloco de texto contém um preço em €.
Quando o HTML real do portal for conhecido, um leitor específico pode substituir a heurística.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Iterable, Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

PRICE_RE = re.compile(r"(\d{1,3}(?:[.\s]\d{3})+|\d{3,5})(?:,\d{1,2})?\s*(?:€|eur\b)", re.I)
M2_RE = re.compile(r"(\d{1,4})(?:[.,]\d+)?\s*m(?:²|2)\b", re.I)
ROOMS_RE = re.compile(r"(\d{1,2})\s*(?:habs?\.?|habitaci|dormitori|dorm\.)", re.I)
BATHS_RE = re.compile(r"(\d{1,2})\s*(?:baños?|banos?|wc)\b", re.I)


@dataclass
class Listing:
    title: str
    url: str
    price: Optional[float]
    size_m2: Optional[float] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    location: str = ""


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def parse_price(text: Any) -> Optional[float]:
    if isinstance(text, (int, float)):
        return float(text) if 50 <= text <= 50_000 else None
    m = PRICE_RE.search(str(text or ""))
    if not m:
        return None
    value = float(re.sub(r"[.\s]", "", m.group(1)))
    return value if 50 <= value <= 50_000 else None


def _int(pattern: re.Pattern, text: str) -> Optional[int]:
    m = pattern.search(text)
    return int(m.group(1)) if m else None


def _details(listing: Listing, text: str) -> Listing:
    listing.size_m2 = listing.size_m2 or (float(m.group(1)) if (m := M2_RE.search(text)) else None)
    listing.bedrooms = listing.bedrooms if listing.bedrooms is not None else _int(ROOMS_RE, text)
    listing.bathrooms = listing.bathrooms if listing.bathrooms is not None else _int(BATHS_RE, text)
    return listing


# --- 1. JSON-LD -------------------------------------------------------------------
def _walk(data: Any) -> Iterable[dict]:
    stack = [data]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, dict):
            for key in ("@graph", "itemListElement", "item", "mainEntity"):
                if key in node:
                    stack.append(node[key])
            if "offers" in node and node.get("url"):
                yield node


def from_json_ld(soup: BeautifulSoup, base: str) -> list[Listing]:
    out = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        for node in _walk(data):
            offers = node["offers"][0] if isinstance(node["offers"], list) and node["offers"] else node["offers"]
            price = parse_price(offers.get("price")) if isinstance(offers, dict) else None
            title = _clean(str(node.get("name", "")))
            listing = Listing(title or "Anúncio", urljoin(base, str(node["url"])), price)
            floor = node.get("floorSize")
            if isinstance(floor, dict) and isinstance(floor.get("value"), (int, float)):
                listing.size_m2 = float(floor["value"])
            if isinstance(node.get("numberOfRooms"), (int, float)):
                listing.bedrooms = int(node["numberOfRooms"])
            out.append(_details(listing, f"{title} {node.get('description', '')}"))
    return [x for x in out if x.price]


# --- 2. Heurística ---------------------------------------------------------------
def _card(a: Tag) -> Tag:
    node = a
    for _ in range(6):
        parent = node.parent
        if parent is None or parent.name in ("body", "html", "main"):
            break
        node = parent
        text = node.get_text(" ")
        if PRICE_RE.search(text) and len(text) > 60:
            return node
    return node


def from_links(soup: BeautifulSoup, base: str) -> list[Listing]:
    host = urlparse(base).hostname
    page_path = urlparse(base).path.rstrip("/")
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        url = urljoin(base, a["href"]).split("#")[0]
        parts = urlparse(url)
        if parts.hostname != host or parts.path.rstrip("/") in ("", page_path) or url in seen:
            continue
        card = _card(a)
        text = _clean(card.get_text(" "))
        if len(text) > 1500:  # bloco grande demais = menu ou página inteira, não um anúncio
            continue
        price = parse_price(text)
        if not price:
            continue
        seen.add(url)
        title = _clean(a.get("title") or a.get_text(" ")) or text[:90]
        out.append(_details(Listing(title[:160], url, price), text))
    return out


def extract(html: str, base_url: str) -> tuple[list[Listing], str]:
    """Anúncios ordenados do menor para o maior preço e o método que funcionou."""
    soup = BeautifulSoup(html, "html.parser")
    for method, reader in (("dados estruturados (JSON-LD)", from_json_ld), ("leitura genérica dos links", from_links)):
        items = reader(soup, base_url)
        if items:
            unique = {x.url: x for x in items}.values()
            return sorted(unique, key=lambda x: x.price or float("inf")), method
    return [], ""
