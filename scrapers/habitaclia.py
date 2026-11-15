"""Coletor Habitaclia (habitaclia.com) — forte em Catalunha e Comunitat Valenciana."""

from __future__ import annotations

from utils.locations import portal_slug

from .base import BaseScraper, SearchParams

_TYPES = {"Ático": "aticos", "Dúplex": "duplex", "Casa / Chalet": "casas", "Estudio": "estudios",
          "Habitación": "habitaciones", "Piso / Apartamento": "pisos"}


class HabitacliaScraper(BaseScraper):
    name = "Habitaclia"
    key = "habitaclia"
    base_url = "https://www.habitaclia.com"
    listing_href_pattern = r"habitaclia\.com/alquiler-[^?]+-i\d+\.htm"
    selectors = {
        "card": "article.js-list-item, article[data-id], article.list-item-container",
        "link": "h3 a, a.list-item-link, a[href*='-i']",
        "title": "h3",
        "price": ".list-item-price, span.font-2, [itemprop='price']",
        "details": ".list-item-feature, p.list-item-feature",
        "description": ".list-item-description",
    }

    def build_urls(self, params: SearchParams) -> list[str]:
        city = portal_slug("habitaclia", params.city, params.city_short_slug)
        kind = _TYPES.get(params.property_type)
        stem = f"alquiler-{kind}-{city}" if kind else f"alquiler-{city}"
        query = self.qs({
            "pmin": params.price_min,
            "pmax": params.price_max,
            "hab": params.min_bedrooms if params.bedrooms else None,
            "ban": params.min_bathrooms,
        })
        # Página 1: stem.htm ; página N: stem-(N-1).htm
        return [f"{self.base_url}/{stem}{'' if p == 1 else f'-{p - 1}'}.htm{query}"
                for p in range(1, params.max_pages + 1)]
