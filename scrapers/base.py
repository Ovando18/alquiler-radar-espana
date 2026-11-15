"""
Núcleo dos coletores do AlquilerRadar España.

Contém:
- ``SearchParams``: parâmetros de busca normalizados, compartilhados por todos os portais.
- ``Listing``: modelo unificado de anúncio.
- Funções de normalização (preço, m², quartos, banheiros, URLs).
- ``BaseScraper``: classe abstrata com estratégia de download resiliente
  (ScraperAPI -> ZenRows -> curl_cffi -> httpx), detecção de bloqueio anti-bot
  e três camadas de parsing (seletores CSS -> JSON-LD -> heurística genérica).
"""

from __future__ import annotations

import json
import logging
import os
import random
import re
import time
import unicodedata
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Optional
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup, Tag

try:  # Impersonação TLS de navegador real (melhor contra anti-bot)
    from curl_cffi import requests as cffi_requests  # type: ignore
except Exception:  # pragma: no cover - dependência opcional
    cffi_requests = None

try:
    import httpx  # type: ignore
except Exception:  # pragma: no cover
    httpx = None

logger = logging.getLogger("alquilerradar.scrapers")

# --------------------------------------------------------------------------- #
# Vocabulário de filtros (fonte única usada pela UI e pelos coletores)
# --------------------------------------------------------------------------- #
PROPERTY_TYPES = [
    "Todos",
    "Piso / Apartamento",
    "Ático",
    "Dúplex",
    "Estudio",
    "Casa / Chalet",
    "Habitación",
]

CONTRACT_TYPES = [
    "Todos",
    "Larga temporada / Residencial",
    "Alquiler temporal / Por meses",
    "Vacacional",
]
CONTRACT_LONG, CONTRACT_TEMP, CONTRACT_VAC = CONTRACT_TYPES[1:]

EXTRAS = [
    "Amueblado",
    "Ascensor",
    "Aire acondicionado",
    "Terraza / Balcón",
    "Garaje / Parking",
    "Piscina",
    "Admite mascotas",
]

# Palavras-chave (sem acento, minúsculas) usadas para detectar extras e tipos no texto
EXTRA_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Amueblado": ("amueblad", "furnished", "mobiliad", "con muebles"),
    "Ascensor": ("ascensor", "elevator", "lift"),
    "Aire acondicionado": ("aire acondicionado", "a/a", "climatizad", "air conditioning", "aire acond"),
    "Terraza / Balcón": ("terraza", "balcon", "terrace", "balcony"),
    "Garaje / Parking": ("garaje", "parking", "plaza de aparcamiento", "cochera"),
    "Piscina": ("piscina", "pool"),
    "Admite mascotas": ("mascota", "pet friendly", "pets allowed", "se admiten animales", "admite animales"),
}

TYPE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Habitación": ("habitacion en", "habitacion para", "room in", "habitacion individual",
                   "habitacion doble", "piso compartido", "shared", "habitacion "),
    "Ático": ("atico", "penthouse"),
    "Dúplex": ("duplex",),
    "Estudio": ("estudio", "studio", "loft"),
    "Casa / Chalet": ("casa", "chalet", "adosado", "pareado", "villa", "bungalow", "unifamiliar", "house"),
    "Piso / Apartamento": ("piso", "apartamento", "apartment", "flat", "vivienda"),
}

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.7,pt;q=0.6",
    "Accept-Encoding": "gzip, deflate, br",
    "Cache-Control": "no-cache",
    "Upgrade-Insecure-Requests": "1",
}

BLOCK_MARKERS = (
    "captcha-delivery", "datadome", "geo.captcha", "px-captcha", "perimeterx",
    "cf-chl", "challenge-platform", "attention required", "access denied",
    "uso indebido", "pardon our interruption", "are you a robot", "robot check",
)


class ScraperError(Exception):
    """Erro genérico de coleta."""


class BlockedError(ScraperError):
    """O portal bloqueou a requisição (anti-bot / captcha / 403)."""


# --------------------------------------------------------------------------- #
# Modelos
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class SearchParams:
    community: str
    province: str
    city: str
    zone: str = ""
    property_type: str = "Todos"
    bedrooms: tuple[int, ...] = ()          # 0 = estudio, 4 = 4+
    min_bathrooms: int = 0
    price_min: int = 0
    price_max: int = 0
    max_price_m2: float = 0.0
    contract: str = "Todos"
    extras: tuple[str, ...] = ()
    strict_extras: bool = False
    max_pages: int = 1

    # ---- auxiliares de slug ------------------------------------------------ #
    @property
    def city_slug(self) -> str:
        return slugify(self.city)

    @property
    def city_short_slug(self) -> str:
        """Primeiro nome de cidades bilíngues: 'Elche / Elx' -> 'elche'."""
        return slugify(self.city.split("/")[0])

    @property
    def province_slug(self) -> str:
        return slugify(self.province)

    @property
    def min_bedrooms(self) -> int:
        return min(self.bedrooms) if self.bedrooms else 0

    def cache_key(self) -> str:
        return json.dumps(asdict(self), sort_keys=True, ensure_ascii=False)


@dataclass
class Listing:
    portal: str
    title: str
    url: str
    price: Optional[float] = None
    size_m2: Optional[float] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    location: str = ""
    property_type: str = ""
    contract: str = ""
    image: str = ""
    description: str = ""
    features: list[str] = field(default_factory=list)
    source: str = "real"  # "real" | "demo"

    @property
    def price_m2(self) -> Optional[float]:
        if self.price and self.size_m2 and self.size_m2 > 0:
            return round(self.price / self.size_m2, 2)
        return None

    @property
    def text_blob(self) -> str:
        return strip_accents(" ".join([self.title, self.description, self.location, *self.features]).lower())

    def detected_extras(self) -> list[str]:
        blob = self.text_blob
        return [extra for extra, kws in EXTRA_KEYWORDS.items() if any(k in blob for k in kws)]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["price_m2"] = self.price_m2
        d["extras_detected"] = ", ".join(self.detected_extras())
        d["features"] = ", ".join(self.features)
        return d


# --------------------------------------------------------------------------- #
# Normalização
# --------------------------------------------------------------------------- #
def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(c))


def slugify(text: str, sep: str = "-") -> str:
    """'Elche / Elx' -> 'elche-elx'; 'L'Hospitalet de Llobregat' -> 'l-hospitalet-de-llobregat'."""
    text = strip_accents(text).lower()
    text = re.sub(r"[^a-z0-9]+", sep, text)
    return text.strip(sep)


def clean_text(text: Optional[str]) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def parse_number(raw: Any) -> Optional[float]:
    """Converte '1.250,50 €' / '1,250.50' / 1250 em float, respeitando o formato espanhol."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    s = re.sub(r"[^\d.,]", "", str(raw))
    if not s:
        return None
    if "," in s and "." in s:
        # O separador que aparece por último é o decimal
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = s.replace(",", "") if len(tail) == 3 else head.replace(",", "") + "." + tail
    elif "." in s:
        head, _, tail = s.rpartition(".")
        if len(tail) == 3:  # '1.250' => milhar
            s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


PRICE_RE = re.compile(r"(\d{1,3}(?:[.\s]\d{3})+|\d+)(?:[.,]\d{1,2})?\s*(?:€|eur)", re.I)
M2_RE = re.compile(r"(\d{1,4}(?:[.,]\d+)?)\s*(?:m²|m2|mts|metros)", re.I)
ROOMS_RE = re.compile(r"(\d{1,2})\s*(?:hab\.?|habitaci|dormitori|dorm\.?|bedroom|rooms?\b)", re.I)
BATHS_RE = re.compile(r"(\d{1,2})\s*(?:baños?|banos?|bathroom|wc|aseos?)", re.I)


def parse_price(text: Any) -> Optional[float]:
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text) if text > 0 else None
    m = PRICE_RE.search(str(text))
    value = parse_number(m.group(0)) if m else parse_number(text)
    if value is None or value < 50 or value > 100_000:  # descarta ruído
        return None
    return value


def parse_m2(text: Any) -> Optional[float]:
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text) if text > 0 else None
    m = M2_RE.search(str(text))
    if not m:
        return None
    value = parse_number(m.group(1))
    return value if value and 5 <= value <= 5000 else None


def parse_rooms(text: Any) -> Optional[int]:
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return int(text)
    s = strip_accents(str(text)).lower()
    if re.search(r"\b(estudio|studio|loft)\b", s):
        return 0
    m = ROOMS_RE.search(s)
    return int(m.group(1)) if m else None


def parse_baths(text: Any) -> Optional[int]:
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return int(text)
    m = BATHS_RE.search(strip_accents(str(text)))
    return int(m.group(1)) if m else None


def absolute_url(base: str, href: Optional[str]) -> str:
    if not href:
        return ""
    href = href.strip()
    if href.startswith("//"):
        return "https:" + href
    url = urljoin(base, href)
    return url.split("#")[0]


def detect_property_type(text: str, default: str = "Piso / Apartamento") -> str:
    blob = strip_accents(text or "").lower()
    for ptype, kws in TYPE_KEYWORDS.items():
        if any(k in blob for k in kws):
            return ptype
    return default


def detect_contract(blob: str) -> str:
    """Infere a modalidade pelo texto (já sem acentos e minúsculo)."""
    if any(k in blob for k in ("vacacional", "vacaciones", "holiday", "por dias", "por semanas")):
        return CONTRACT_VAC
    if any(k in blob for k in ("temporada", "temporal", "por meses", "mid-term", "estudiantes", "curso escolar")):
        return CONTRACT_TEMP
    return ""


# --------------------------------------------------------------------------- #
# Classe base
# --------------------------------------------------------------------------- #
class BaseScraper(ABC):
    """Contrato de um coletor de portal.

    Subclasses definem ``name``, ``base_url`` e ``build_urls()``; opcionalmente
    sobrescrevem ``parse()`` ou só declaram seletores em ``selectors``.
    """

    name: str = "base"
    key: str = "base"
    base_url: str = ""
    timeout: float = 20.0
    # Contrato padrão dos anúncios desse portal (ex.: Spotahome = temporal)
    default_contract: str = CONTRACT_LONG
    # Regex do href que identifica um anúncio (heurística genérica)
    listing_href_pattern: Optional[str] = None
    # Seletores CSS declarativos (opcionais)
    selectors: dict[str, str] = {}
    # Renderização JS no proxy pago (SPAs)
    needs_js: bool = False

    def __init__(self) -> None:
        self.scraperapi_key = os.getenv("SCRAPERAPI_KEY", "").strip()
        self.zenrows_key = os.getenv("ZENROWS_API_KEY", "").strip()
        self.http_proxy = os.getenv("SCRAPER_PROXY_URL", "").strip()
        self.last_strategy: str = ""

    # ---- API pública ------------------------------------------------------ #
    def supports(self, params: SearchParams) -> bool:
        """Retorna False quando o portal não cobre a busca (ex.: cidade fora da área)."""
        return True

    @abstractmethod
    def build_urls(self, params: SearchParams) -> list[str]:
        """Uma URL por página de resultados."""

    def search(self, params: SearchParams) -> list[Listing]:
        if not self.supports(params):
            return []
        results: list[Listing] = []
        urls = self.build_urls(params)[: max(1, params.max_pages)]
        for i, url in enumerate(urls):
            html = self.fetch(url)
            page = self.parse(html, params)
            for item in page:
                item.contract = item.contract or detect_contract(item.text_blob) or (
                    params.contract if params.contract != "Todos" else self.default_contract
                )
            results.extend(page)
            if not page:
                break
            if i < len(urls) - 1:
                time.sleep(random.uniform(0.8, 1.8))  # cortesia entre páginas
        return results

    # ---- Download --------------------------------------------------------- #
    def fetch(self, url: str) -> str:
        """Tenta as estratégias em ordem e devolve o HTML da primeira que funcionar."""
        errors: list[str] = []
        for strategy in self._strategies():
            try:
                html = strategy(url)
                self._raise_if_blocked(html)
                self.last_strategy = _label(strategy)
                return html
            except BlockedError as exc:
                errors.append(f"{_label(strategy)}: bloqueado ({exc})")
            except Exception as exc:  # noqa: BLE001 - cada estratégia é isolada
                errors.append(f"{_label(strategy)}: {_friendly(exc)}")
        if any("bloqueado" in e for e in errors):
            raise BlockedError(" | ".join(errors))
        raise ScraperError(" | ".join(errors) or "nenhuma estratégia de download disponível")

    def _strategies(self):
        strategies = []
        if self.scraperapi_key:
            strategies.append(self._via_scraperapi)
        if self.zenrows_key:
            strategies.append(self._via_zenrows)
        if cffi_requests is not None:
            strategies.append(self._via_curl_cffi)
        if httpx is not None:
            strategies.append(self._via_httpx)
        return strategies

    def _check_status(self, status: int, body: str) -> str:
        if status in (401, 403, 405, 429, 503):
            raise BlockedError(f"HTTP {status}")
        if status >= 400:
            raise ScraperError(f"HTTP {status}")
        return body

    def _via_scraperapi(self, url: str) -> str:
        assert httpx is not None
        query = {"api_key": self.scraperapi_key, "url": url, "country_code": "es"}
        if self.needs_js:
            query["render"] = "true"
        r = httpx.get("https://api.scraperapi.com/", params=query, timeout=self.timeout * 3)
        return self._check_status(r.status_code, r.text)

    def _via_zenrows(self, url: str) -> str:
        assert httpx is not None
        query = {"apikey": self.zenrows_key, "url": url, "premium_proxy": "true", "proxy_country": "es"}
        if self.needs_js:
            query["js_render"] = "true"
        r = httpx.get("https://api.zenrows.com/v1/", params=query, timeout=self.timeout * 3)
        return self._check_status(r.status_code, r.text)

    def _via_curl_cffi(self, url: str) -> str:
        proxies = {"http": self.http_proxy, "https": self.http_proxy} if self.http_proxy else None
        r = cffi_requests.get(  # type: ignore[union-attr]
            url,
            headers={k: v for k, v in DEFAULT_HEADERS.items() if k != "User-Agent"},
            impersonate="chrome",
            timeout=self.timeout,
            proxies=proxies,
            allow_redirects=True,
        )
        return self._check_status(r.status_code, r.text)

    def _via_httpx(self, url: str) -> str:
        assert httpx is not None
        kwargs: dict[str, Any] = {"headers": DEFAULT_HEADERS, "timeout": self.timeout, "follow_redirects": True}
        if self.http_proxy:
            kwargs["proxy"] = self.http_proxy
        with httpx.Client(**kwargs) as client:
            r = client.get(url)
        return self._check_status(r.status_code, r.text)

    @staticmethod
    def _raise_if_blocked(html: str) -> None:
        if not html or len(html) < 500:
            raise BlockedError("resposta vazia")
        head = html[:6000].lower()
        if any(marker in head for marker in BLOCK_MARKERS):
            raise BlockedError("página de desafio anti-bot")

    # ---- Parsing ---------------------------------------------------------- #
    def parse(self, html: str, params: SearchParams) -> list[Listing]:
        soup = BeautifulSoup(html, "lxml")
        for parser in (self.parse_selectors, self.parse_json_ld, self.parse_generic):
            try:
                items = parser(soup, params)
            except Exception as exc:  # noqa: BLE001
                logger.debug("%s: parser %s falhou: %s", self.name, parser.__name__, exc)
                items = []
            items = [i for i in items if i.url and (i.price or i.title)]
            if items:
                return self._unique(items)
        return []

    def parse_selectors(self, soup: BeautifulSoup, params: SearchParams) -> list[Listing]:
        sel = self.selectors
        if not sel.get("card"):
            return []
        items: list[Listing] = []
        for card in soup.select(sel["card"]):
            link = card.select_one(sel["link"]) if sel.get("link") else card.find("a", href=True)
            if not link or not link.get("href"):
                continue
            title_el = card.select_one(sel["title"]) if sel.get("title") else link
            price_el = card.select_one(sel["price"]) if sel.get("price") else None
            details = " · ".join(clean_text(e.get_text(" ")) for e in card.select(sel.get("details", "_none_")))
            all_text = clean_text(card.get_text(" "))
            img = card.select_one("img")
            title = clean_text(title_el.get_text(" ")) if title_el else ""
            desc_el = card.select_one(sel["description"]) if sel.get("description") else None
            items.append(self._make_listing(
                title=title or clean_text(link.get("title", "")),
                url=absolute_url(self.base_url, link["href"]),
                price_text=price_el.get_text(" ") if price_el else all_text,
                details=details or all_text,
                description=clean_text(desc_el.get_text(" ")) if desc_el else "",
                image=self._img_src(img),
                params=params,
            ))
        return items

    def parse_json_ld(self, soup: BeautifulSoup, params: SearchParams) -> list[Listing]:
        items: list[Listing] = []
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
            except (json.JSONDecodeError, TypeError):
                continue
            for node in _walk_json_ld(data):
                url = node.get("url") or node.get("@id") or ""
                if not isinstance(url, str) or not url.startswith("http") or url.rstrip("/") == self.base_url.rstrip("/"):
                    continue
                offers = node.get("offers") or {}
                if isinstance(offers, list):
                    offers = offers[0] if offers else {}
                price = offers.get("price") if isinstance(offers, dict) else None
                floor = node.get("floorSize") or {}
                size = floor.get("value") if isinstance(floor, dict) else floor
                address = node.get("address") or {}
                location = ", ".join(
                    str(address.get(k)) for k in ("streetAddress", "addressLocality") if isinstance(address, dict) and address.get(k)
                )
                image = node.get("image") or ""
                if isinstance(image, list):
                    image = image[0] if image else ""
                if isinstance(image, dict):
                    image = image.get("url", "")
                title = clean_text(node.get("name") or "")
                desc = clean_text(node.get("description") or "")[:400]
                listing = self._make_listing(
                    title=title, url=url, price_text=price, details=f"{title} {desc}",
                    description=desc, image=str(image), params=params, location=location,
                )
                listing.size_m2 = parse_m2(size) if not isinstance(size, (int, float)) else float(size) or listing.size_m2
                rooms = node.get("numberOfRooms") or node.get("numberOfBedrooms")
                if isinstance(rooms, dict):
                    rooms = rooms.get("value")
                if rooms is not None:
                    listing.bedrooms = parse_rooms(rooms) if isinstance(rooms, str) else int(rooms)
                baths = node.get("numberOfBathroomsTotal")
                if isinstance(baths, (int, float)):
                    listing.bathrooms = int(baths)
                items.append(listing)
        return [i for i in items if i.price]

    def parse_generic(self, soup: BeautifulSoup, params: SearchParams) -> list[Listing]:
        """Heurística independente de markup: âncoras de anúncio + regex no texto do card."""
        if not self.listing_href_pattern:
            return []
        pattern = re.compile(self.listing_href_pattern)
        items: list[Listing] = []
        seen: set[str] = set()
        for a in soup.find_all("a", href=True):
            href = absolute_url(self.base_url, a["href"])
            if not pattern.search(href) or href in seen:
                continue
            card = _climb_to_card(a)
            text = clean_text(card.get_text(" "))
            if not PRICE_RE.search(text):
                continue
            seen.add(href)
            title = clean_text(a.get("title") or a.get_text(" ")) or text[:90]
            items.append(self._make_listing(
                title=title[:160], url=href, price_text=text, details=text,
                description=text[:300], image=self._img_src(card.find("img")), params=params,
            ))
        return items

    # ---- utilidades -------------------------------------------------------- #
    def _make_listing(
        self, *, title: str, url: str, price_text: Any, details: str, params: SearchParams,
        description: str = "", image: str = "", location: str = "",
    ) -> Listing:
        blob = f"{title} {details}"
        ptype_default = params.property_type if params.property_type != "Todos" else "Piso / Apartamento"
        features = [f for f in re.split(r"\s*[·|•]\s*", details) if 0 < len(f) < 40][:8]
        return Listing(
            portal=self.name,
            title=title or "Anuncio sin título",
            url=url,
            price=parse_price(price_text),
            size_m2=parse_m2(blob),
            bedrooms=parse_rooms(blob),
            bathrooms=parse_baths(blob),
            location=location or (f"{params.zone}, {params.city}" if params.zone else params.city),
            property_type=detect_property_type(title, ptype_default),
            image=image,
            description=description,
            features=features,
        )

    @staticmethod
    def _img_src(img: Optional[Tag]) -> str:
        if not img:
            return ""
        for attr in ("src", "data-src", "data-lazy", "data-original"):
            val = img.get(attr)
            if val and not str(val).startswith("data:"):
                return absolute_url("https://", str(val)) if str(val).startswith("//") else str(val)
        srcset = img.get("srcset") or img.get("data-srcset")
        return str(srcset).split(",")[0].split(" ")[0] if srcset else ""

    @staticmethod
    def _unique(items: Iterable[Listing]) -> list[Listing]:
        out, seen = [], set()
        for it in items:
            if it.url in seen:
                continue
            seen.add(it.url)
            out.append(it)
        return out

    @staticmethod
    def qs(params: dict[str, Any]) -> str:
        clean = {k: v for k, v in params.items() if v not in (None, "", 0, False)}
        return ("?" + urlencode(clean, doseq=True)) if clean else ""


def _label(strategy) -> str:
    return strategy.__name__.removeprefix("_via_").replace("_", " ")


def _friendly(exc: Exception) -> str:
    text = str(exc)
    if "CONNECT tunnel" in text or "ProxyError" in type(exc).__name__ or "407" in text:
        return "conexão recusada pelo proxy/rede"
    if "timed out" in text.lower() or "Timeout" in type(exc).__name__:
        return "tempo de resposta esgotado"
    if "resolve" in text.lower():
        return "falha de DNS"
    return f"{type(exc).__name__}: {text.split('. See ')[0][:140]}"


def _walk_json_ld(data: Any) -> Iterable[dict]:
    """Percorre JSON-LD (listas, @graph, ItemList.itemListElement) produzindo nós de anúncio."""
    stack = [data]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, dict):
            if "@graph" in node:
                stack.append(node["@graph"])
            if "itemListElement" in node:
                stack.append(node["itemListElement"])
            if "item" in node and isinstance(node["item"], dict):
                stack.append(node["item"])
            if "offers" in node or "floorSize" in node or "numberOfRooms" in node:
                yield node


def _climb_to_card(tag: Tag, max_levels: int = 6) -> Tag:
    """Sobe na árvore até um contêiner que pareça um card (article/li/div com preço)."""
    node = tag
    for _ in range(max_levels):
        parent = node.parent
        if parent is None or parent.name in ("body", "html", "main"):
            break
        node = parent
        if node.name in ("article", "li"):
            return node
        if len(node.get_text(" ")) > 120 and PRICE_RE.search(node.get_text(" ")):
            return node
    return node
