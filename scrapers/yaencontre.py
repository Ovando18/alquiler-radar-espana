"""Coletor Yaencontre (yaencontre.com)."""

from __future__ import annotations

from utils.locations import portal_slug

from .base import BaseScraper, SearchParams

_TYPES = {"Ático": "aticos", "Dúplex": "duplex", "Casa / Chalet": "casas", "Estudio": "estudios",
          "Piso / Apartamento": "pisos", "Habitación": "habitaciones"}


class YaencontreScraper(BaseScraper):
    name = "Yaencontre"
    key = "yaencontre"
    base_url = "https://www.yaencontre.com"
    needs_js = True
    listing_href_pattern = r"yaencontre\.com/alquiler/[^?]*inmueble-[\w-]+"
    selectors = {
        "card": "article",
        "link": "a[href*='/alquiler/']",
        "title": "h3, h2, a[href*='/alquiler/']",
        "price": "[class*='price'], [class*='Price']",
        "details": "[class*='feature'], [class*='Feature'], li",
    }

    def build_urls(self, params: SearchParams) -> list[str]:
        kind = _TYPES.get(params.property_type, "viviendas")
        city = portal_slug("yaencontre", params.city, params.city_short_slug)
        filters = []
        if params.price_min:
            filters.append(f"precio-desde-{params.price_min}")
        if params.price_max:
            filters.append(f"precio-hasta-{params.price_max}")
        if params.bedrooms and params.property_type != "Habitación":
            filters.append(f"{params.min_bedrooms}-habitaciones")
        base = f"{self.base_url}/alquiler/{kind}/{city}"
        if filters:
            base += "/f-" + "-".join(filters)
        return [base if p == 1 else f"{base}/pag-{p}" for p in range(1, params.max_pages + 1)]
