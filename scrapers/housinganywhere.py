"""Coletor HousingAnywhere — média temporada, foco em estudantes e expatriados."""

from __future__ import annotations

from .base import CONTRACT_TEMP, BaseScraper, SearchParams, strip_accents

SUPPORTED_CITIES = {"Madrid", "Barcelona", "Valencia", "Sevilla", "Malaga", "Alicante", "Granada",
                    "Bilbao", "Zaragoza", "Salamanca", "Palma", "Murcia", "Cordoba", "Santander",
                    "Las Palmas de Gran Canaria", "Santa Cruz de Tenerife"}
_TYPES = {"Habitación": "private-room-for-rent", "Estudio": "studio-for-rent",
          "Piso / Apartamento": "apartment-for-rent", "Ático": "apartment-for-rent", "Dúplex": "apartment-for-rent"}


class HousingAnywhereScraper(BaseScraper):
    name = "HousingAnywhere"
    key = "housinganywhere"
    base_url = "https://housinganywhere.com"
    default_contract = CONTRACT_TEMP
    needs_js = True
    listing_href_pattern = r"housinganywhere\.com/room/ut\d+"
    selectors = {
        "card": "[data-test-locator*='ListingCard'], a[href*='/room/ut']",
        "link": "a[href*='/room/ut']",
        "title": "h2, h3, [class*='title']",
        "price": "[class*='price'], [class*='Price']",
        "details": "[class*='facility'], li, span",
    }

    def _city(self, params: SearchParams) -> str:
        name = strip_accents(params.city.split("/")[0].strip())
        name = {"Palma de Mallorca": "Palma"}.get(name, name)
        return name

    def supports(self, params: SearchParams) -> bool:
        return self._city(params) in SUPPORTED_CITIES and params.property_type != "Casa / Chalet" and (
            params.contract in ("Todos", CONTRACT_TEMP)
        )

    def build_urls(self, params: SearchParams) -> list[str]:
        city = self._city(params).replace(" ", "-")
        base = f"{self.base_url}/s/{city}--Spain"
        if params.property_type in _TYPES:
            base += f"/{_TYPES[params.property_type]}"
        query = {"priceMin": params.price_min * 100 if params.price_min else None,  # API usa centavos
                 "priceMax": params.price_max * 100 if params.price_max else None,
                 "furniture": "furnished" if "Amueblado" in params.extras else None}
        return [base + self.qs({**query, "page": p if p > 1 else None}) for p in range(1, params.max_pages + 1)]
