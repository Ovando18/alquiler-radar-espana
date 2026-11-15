"""Coletor Pisos.com — HTML server-side, geralmente o mais acessível sem proxy."""

from __future__ import annotations

from utils.locations import portal_slug

from .base import BaseScraper, SearchParams

_TYPES = {"Ático": "aticos", "Dúplex": "duplex", "Casa / Chalet": "casas", "Estudio": "estudios",
          "Piso / Apartamento": "pisos", "Habitación": "pisos"}


class PisosScraper(BaseScraper):
    name = "Pisos.com"
    key = "pisos"
    base_url = "https://www.pisos.com"
    listing_href_pattern = r"pisos\.com/alquilar/[^?]+"
    selectors = {
        "card": "div.ad-preview",
        "link": "a.ad-preview__title, a[href*='/alquilar/']",
        "title": "a.ad-preview__title",
        "price": ".ad-preview__price",
        "details": ".ad-preview__char",
        "description": ".ad-preview__description",
    }

    def build_urls(self, params: SearchParams) -> list[str]:
        kind = _TYPES.get(params.property_type, "pisos")
        city = portal_slug("pisos", params.city, params.city_short_slug)
        base = f"{self.base_url}/alquiler/{kind}-{city}/"
        if params.price_min:
            base += f"desde-{params.price_min}/"
        if params.price_max:
            base += f"hasta-{params.price_max}/"
        return [base if p == 1 else f"{base}{p}/" for p in range(1, params.max_pages + 1)]
