"""
Modo demonstração: gera anúncios SINTÉTICOS, determinísticos e coerentes com os filtros.

Usado quando os portais bloqueiam a coleta (comum em IPs de cloud sem proxy pago) ou quando
o usuário escolhe explicitamente o modo demo. Todos os registros saem com ``source="demo"``
e a UI exibe um aviso. As URLs apontam para a página de busca real do portal (não para
anúncios inexistentes).
"""

from __future__ import annotations

import hashlib
import random

from scrapers.base import (
    CONTRACT_LONG,
    CONTRACT_TEMP,
    CONTRACT_TYPES,
    CONTRACT_VAC,
    EXTRAS,
    PROPERTY_TYPES,
    BaseScraper,
    Listing,
    SearchParams,
)

from .locations import rent_reference, zones

_STREETS = ["Calle Mayor", "Avenida de la Constitución", "Calle del Sol", "Paseo Marítimo", "Calle Real",
            "Avenida de Andalucía", "Calle San Vicente", "Plaza de España", "Calle Reina Victoria",
            "Avenida del Puerto", "Calle de la Luna", "Ronda Sur", "Calle Jorge Juan", "Calle Valencia",
            "Avenida Libertad", "Calle Doctor Fleming", "Calle Gran Vía", "Calle de Alfonso XII"]

_SIZE = {"Habitación": (9, 18), "Estudio": (25, 45), "Piso / Apartamento": (50, 120), "Ático": (60, 140),
         "Dúplex": (85, 170), "Casa / Chalet": (110, 320)}
_PREMIUM = {"Ático": 1.15, "Dúplex": 1.08, "Casa / Chalet": 0.92, "Estudio": 1.12,
            "Habitación": 1.0, "Piso / Apartamento": 1.0}
_CONTRACT_FACTOR = {CONTRACT_LONG: 1.0, CONTRACT_TEMP: 1.3, CONTRACT_VAC: 1.6}
_TITLE = {"Piso / Apartamento": "Piso", "Ático": "Ático", "Dúplex": "Dúplex", "Estudio": "Estudio",
          "Casa / Chalet": "Chalet", "Habitación": "Habitación"}


def _seed(*parts: str) -> int:
    return int(hashlib.sha256("|".join(parts).encode()).hexdigest()[:12], 16)


def generate(params: SearchParams, scraper: BaseScraper, n: int = 14) -> list[Listing]:
    """Gera ``n`` anúncios sintéticos de um portal, já dentro dos filtros pedidos."""
    rng = random.Random(_seed(params.cache_key(), scraper.key))
    ref_m2 = rent_reference(params.community, params.province, params.city)
    try:
        search_url = scraper.build_urls(params)[0]
    except Exception:  # noqa: BLE001
        search_url = scraper.base_url

    types = [params.property_type] if params.property_type != "Todos" else PROPERTY_TYPES[1:6]
    if params.property_type == "Todos" and params.bedrooms:
        # Estudio só entra se "Estudio (0)" foi pedido; se só ele foi pedido, só estudios
        types = [t for t in types if t != "Estudio"] if 0 not in params.bedrooms else types
        if set(params.bedrooms) == {0}:
            types = ["Estudio"]
    if scraper.key in ("spotahome", "housinganywhere"):
        types = [t for t in types if t != "Casa / Chalet"] or ["Piso / Apartamento"]
    contracts = [params.contract] if params.contract != "Todos" else [scraper.default_contract]
    if params.contract == "Todos" and scraper.default_contract == CONTRACT_LONG:
        contracts = [CONTRACT_LONG] * 6 + [CONTRACT_TEMP] * 2 + [CONTRACT_VAC]
    zone_pool = [params.zone] if params.zone else zones(params.city)

    out: list[Listing] = []
    attempts = 0
    while len(out) < n and attempts < n * 40:
        attempts += 1
        ptype = rng.choice(types)
        if ptype in ("Estudio", "Habitación"):
            rooms = 0 if ptype == "Estudio" else 1
        else:
            wanted = sorted(b for b in params.bedrooms if b > 0)
            rooms = rng.choice(wanted) if wanted else rng.choice([1, 2, 2, 3, 3, 4])
            if rooms == 4:
                rooms = rng.choice([4, 4, 5])
        lo, hi = _SIZE[ptype]
        size = round(rng.uniform(lo, hi) * (0.75 + 0.12 * max(rooms, 1)) if ptype not in ("Estudio", "Habitación") else rng.uniform(lo, hi))
        baths = 1 if rooms <= 1 else rng.choice([1, 2, 2]) if rooms == 2 else rng.choice([2, 2, 3])
        if params.min_bathrooms and baths < params.min_bathrooms:
            baths = params.min_bathrooms
        contract = rng.choice(contracts)
        extras = set(params.extras) | {e for e in EXTRAS if rng.random() < 0.3}
        if ptype == "Habitación":
            price = round(rng.uniform(0.75, 1.35) * ref_m2 * 28 / 10) * 10
        else:
            factor = _PREMIUM[ptype] * _CONTRACT_FACTOR.get(contract, 1.0) * rng.uniform(0.82, 1.22)
            factor *= 1.06 if "Amueblado" in extras else 1.0
            factor *= 1.05 if "Piscina" in extras else 1.0
            price = round(size * ref_m2 * factor / 10) * 10
        if params.price_min and price < params.price_min:
            continue
        if params.price_max and price > params.price_max:
            continue
        if params.max_price_m2 and size and price / size > params.max_price_m2:
            continue
        zone = rng.choice(zone_pool)
        street = rng.choice(_STREETS)
        floor = rng.choice(["bajo", "1ª planta", "2ª planta", "3ª planta", "4ª planta", "5ª planta"])
        rooms_txt = "estudio" if rooms == 0 else f"{rooms} hab."
        title = f"{_TITLE[ptype]} en {street}, {zone}"
        features = [f"{size} m²", rooms_txt, f"{baths} baño{'s' if baths > 1 else ''}", floor, *sorted(extras)]
        out.append(Listing(
            portal=scraper.name,
            title=title,
            url=search_url,
            price=float(price),
            size_m2=float(size),
            bedrooms=rooms,
            bathrooms=baths,
            location=f"{zone}, {params.city}",
            property_type=ptype,
            contract=contract,
            image="",
            description=(f"{_TITLE[ptype]} de {size} m² en {zone}. "
                         f"{'Totalmente amueblado. ' if 'Amueblado' in extras else ''}"
                         f"Contrato: {contract.lower()}. Datos de demostración."),
            features=features,
            source="demo",
        ))
    return out


def inject_cross_portal_duplicates(listings: list[Listing], ratio: float = 0.12, seed: int = 7) -> list[Listing]:
    """Simula o mesmo imóvel anunciado em mais de um portal (para demonstrar a deduplicação)."""
    portals = sorted({li.portal for li in listings})
    if len(portals) < 2:
        return listings
    rng = random.Random(seed + len(listings))
    extra: list[Listing] = []
    for li in rng.sample(listings, k=int(len(listings) * ratio)):
        other = rng.choice([p for p in portals if p != li.portal])
        clone = Listing(**{**li.__dict__, "portal": other, "features": list(li.features)})
        extra.append(clone)
    return listings + extra


__all__ = ["generate", "inject_cross_portal_duplicates", "CONTRACT_TYPES"]
