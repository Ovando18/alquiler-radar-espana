"""Coletor Milanuncios (milanuncios.com) — classificados; anti-bot agressivo (Adevinta)."""

from __future__ import annotations

from utils.locations import portal_slug

from .base import CONTRACT_TEMP, CONTRACT_VAC, BaseScraper, SearchParams

_SECTIONS = {"Habitación": "alquiler-de-habitaciones", "Casa / Chalet": "alquiler-de-casas",
             "Ático": "alquiler-de-aticos", "Dúplex": "alquiler-de-duplex"}


class MilanunciosScraper(BaseScraper):
    name = "Milanuncios"
    key = "milanuncios"
    base_url = "https://www.milanuncios.com"
    needs_js = True
    listing_href_pattern = r"milanuncios\.com/[\w-]+/[\w-]+-\d+\.htm"
    selectors = {
        "card": "article.ma-AdCardV2, article[class*='AdCard']",
        "link": "a.ma-AdCardListingV2-TitleLink, a[href$='.htm']",
        "title": "h2, a.ma-AdCardListingV2-TitleLink",
        "price": ".ma-AdPrice-value, [class*='AdPrice']",
        "details": ".ma-AdTag-label, [class*='AdTag']",
        "description": ".ma-AdCardV2-description, p[class*='description']",
    }

    def build_urls(self, params: SearchParams) -> list[str]:
        section = _SECTIONS.get(params.property_type, "alquiler-de-pisos")
        if params.contract == CONTRACT_VAC:
            section = "alquiler-vacaciones"
        city = portal_slug("milanuncios", params.city, params.city_short_slug)
        query = {
            "desde": params.price_min,
            "hasta": params.price_max,
            "dormitorios": params.min_bedrooms if params.bedrooms else None,
            "banos": params.min_bathrooms,
            "temporada": "true" if params.contract == CONTRACT_TEMP else None,
        }
        base = f"{self.base_url}/{section}-en-{city}-{params.province_slug}/"
        return [base + self.qs({**query, "pagina": p if p > 1 else None}) for p in range(1, params.max_pages + 1)]
