"""
"Minha lista de imóveis": anúncios que a própria pessoa encontrou nos portais e colou no painel.

O painel não busca nada sozinho. Ele organiza o que a pessoa trouxe: ordena por preço,
calcula €/m² e o custo de entrada estimado e acompanha um checklist curto por anúncio.
A lista vive na sessão do navegador; para guardar, a pessoa baixa um CSV e o carrega depois.
"""

from __future__ import annotations

import csv
import io
import uuid
from dataclasses import asdict, dataclass, field, fields
from typing import Optional
from urllib.parse import urlparse

from . import costs
from .filters import CONTRACT_LONG, CONTRACT_TEMP, CONTRACT_VAC
from .portals import PORTALS

CONTRACT_OPTIONS = [CONTRACT_LONG, CONTRACT_TEMP, CONTRACT_VAC]

# Checklist curto, por anúncio (o completo fica na aba "Checklist antigolpe")
ITEM_CHECKS = [
    ("visita", "Visitei ou fiz videochamada ao vivo no imóvel"),
    ("dono", "Confirmei quem é o proprietário (nota simple)"),
    ("contrato", "Recebi e li o contrato por escrito"),
    ("pagamento", "Pagamento por transferência a conta em nome do proprietário ou imobiliária"),
    ("recibo", "Guardei recibo de cada valor pago"),
]


def _domain(home_url: str) -> str:
    host = urlparse(home_url).hostname or ""
    return host.removeprefix("www.")


PORTAL_DOMAINS = {_domain(p.home_url): p.name for p in PORTALS}


@dataclass
class Item:
    url: str
    price: float
    size_m2: Optional[float] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    area: str = ""
    title: str = ""
    contract: str = CONTRACT_LONG
    notes: str = ""
    checks: list[str] = field(default_factory=list)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])

    @property
    def portal(self) -> str:
        return detect_portal(self.url) or "Outro site"

    @property
    def price_m2(self) -> Optional[float]:
        return round(self.price / self.size_m2, 2) if self.size_m2 else None

    def entry_cost(self) -> tuple[float, float]:
        """(total estimado na entrada, parte devolvível), com os padrões da calculadora."""
        total, refundable, _ = costs.totals(costs.compute(costs.default_inputs(self.contract, self.price)))
        return total, refundable


def detect_portal(url: str) -> Optional[str]:
    host = (urlparse(url).hostname or "").lower()
    for domain, name in PORTAL_DOMAINS.items():
        if host == domain or host.endswith("." + domain):
            return name
    return None


def validate(url: str, price: float, items: list[Item]) -> tuple[list[str], list[str]]:
    """(erros que impedem adicionar, avisos)."""
    errors, warnings = [], []
    url = url.strip()
    parts = urlparse(url)
    if parts.scheme != "https" or not parts.hostname:
        errors.append("Cole o link completo do anúncio, começando com https://")
    elif detect_portal(url) is None:
        warnings.append("Este link não é de nenhum dos portais conhecidos. Tenha cuidado redobrado: "
                        "confira se o site é legítimo antes de enviar dados ou dinheiro.")
    elif parts.path.strip("/") == "":
        errors.append("Esse é o link da página inicial do portal. Cole o link do anúncio.")
    if not price or price <= 0:
        errors.append("Informe o preço mensal em euros.")
    if any(i.url == url for i in items):
        errors.append("Este anúncio já está na sua lista.")
    return errors, warnings


def sorted_by_price(items: list[Item]) -> list[Item]:
    return sorted(items, key=lambda i: (i.price, i.price_m2 or 0))


# --- CSV ------------------------------------------------------------------------------
CSV_FIELDS = ["url", "title", "price", "size_m2", "bedrooms", "bathrooms", "area", "contract", "notes", "checks"]


def to_csv(items: list[Item]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_FIELDS, delimiter=";")
    writer.writeheader()
    for item in sorted_by_price(items):
        row = {k: v for k, v in asdict(item).items() if k in CSV_FIELDS}
        row["checks"] = ",".join(item.checks)
        writer.writerow({k: "" if v is None else v for k, v in row.items()})
    return buf.getvalue().encode("utf-8-sig")


def _num(value: str, cast):
    value = (value or "").strip().replace(",", ".")
    try:
        return cast(float(value)) if value else None
    except ValueError:
        return None


def from_csv(data: bytes) -> tuple[list[Item], int]:
    """(itens válidos, linhas ignoradas)."""
    text = data.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text), delimiter=";")
    items: list[Item] = []
    skipped = 0
    valid_checks = {k for k, _ in ITEM_CHECKS}
    for row in reader:
        url, price = (row.get("url") or "").strip(), _num(row.get("price", ""), float)
        errors, _ = validate(url, price or 0, items)
        if errors:
            skipped += 1
            continue
        contract = row.get("contract") or CONTRACT_LONG
        items.append(Item(
            url=url, price=price, size_m2=_num(row.get("size_m2", ""), float),
            bedrooms=_num(row.get("bedrooms", ""), int), bathrooms=_num(row.get("bathrooms", ""), int),
            area=(row.get("area") or "").strip(), title=(row.get("title") or "").strip()[:140],
            contract=contract if contract in CONTRACT_OPTIONS else CONTRACT_LONG,
            notes=(row.get("notes") or "").strip(),
            checks=[c for c in (row.get("checks") or "").split(",") if c in valid_checks],
        ))
    return items, skipped


assert {f.name for f in fields(Item)} >= set(CSV_FIELDS)
