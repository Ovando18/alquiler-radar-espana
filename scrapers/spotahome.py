"""Coletor Spotahome — média temporada (1 a 11+ meses), apenas grandes cidades."""

from __future__ import annotations

from .base import CONTRACT_TEMP, BaseScraper, SearchParams, slugify

SUPPORTED_CITIES = {"madrid", "barcelona", "valencia", "sevilla", "malaga", "alicante", "granada",
                    "bilbao", "zaragoza", "salamanca", "san-sebastian"}
_TYPES = {"Habitación": "rooms", "Estudio": "studios", "Piso / Apartamento": "apartments",
          "Ático": "apartments", "Dúplex": "apartments"}


class SpotahomeScraper(BaseScraper):
    name = "Spotahome"
    key = "spotahome"
    base_url = "https://www.spotahome.com"
    default_contract = CONTRACT_TEMP
    needs_js = True
    listing_href_pattern = r"spotahome\.com/[^?]*for-rent[^?]*/\d+"
    selectors = {
        "card": "[data-testid*='property-card'], article, div[class*='HomecardContent']",
        "link": "a[href*='for-rent']",
        "title": "h3, h2, [class*='title']",
        "price": "[class*='price'], [class*='Price']",
        "details": "[class*='feature'], li",
    }

    def _city(self, params: SearchParams) -> str:
        city = slugify(params.city.split("/")[0])
        return {"donostia": "san-sebastian", "san-sebastian-donostia": "san-sebastian"}.get(city, city)

    def supports(self, params: SearchParams) -> bool:
        return self._city(params) in SUPPORTED_CITIES and params.property_type != "Casa / Chalet" and (
            params.contract in ("Todos", CONTRACT_TEMP)
        )

    def build_urls(self, params: SearchParams) -> list[str]:
        kind = _TYPES.get(params.property_type)
        base = f"{self.base_url}/s/{self._city(params)}--spain"
        if kind:
            base += f"/for-rent:{kind}"
        budget = f"{params.price_min or 0}-{params.price_max}" if params.price_max else None
        query = {"budget": budget, "bathrooms": params.min_bathrooms or None}
        return [base + self.qs({**query, "page": p if p > 1 else None}) for p in range(1, params.max_pages + 1)]
