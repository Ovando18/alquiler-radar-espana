"""Coletor Fotocasa (fotocasa.es) — SPA React; com proxy pago usa renderização JS."""

from __future__ import annotations

from utils.locations import portal_slug

from .base import BaseScraper, SearchParams

_EXTRAS = {"Amueblado": "furnished", "Ascensor": "elevator", "Aire acondicionado": "airConditioner",
           "Terraza / Balcón": "terrace", "Garaje / Parking": "parking", "Piscina": "swimmingPool",
           "Admite mascotas": "petsAllowed"}


class FotocasaScraper(BaseScraper):
    name = "Fotocasa"
    key = "fotocasa"
    base_url = "https://www.fotocasa.es"
    needs_js = True
    listing_href_pattern = r"fotocasa\.es/es/alquiler/(vivienda|habitacion)[^?]*/\d+/d"
    selectors = {
        "card": "article",
        "link": "a[href*='/es/alquiler/']",
        "title": "h3, span[class*='Title'], a[href*='/es/alquiler/']",
        "price": "span[class*='Price'], [class*='price']",
        "details": "li, span[class*='Feature']",
    }

    def build_urls(self, params: SearchParams) -> list[str]:
        section = "habitaciones" if params.property_type == "Habitación" else "viviendas"
        location = portal_slug("fotocasa", params.city, params.city_slug)
        query = {
            "minPrice": params.price_min,
            "maxPrice": params.price_max,
            "minRooms": params.min_bedrooms if params.bedrooms and params.property_type != "Habitación" else None,
            "minBathrooms": params.min_bathrooms,
            "combinedLocationIds": None,
        }
        for extra in params.extras:
            if extra in _EXTRAS:
                query[_EXTRAS[extra]] = "true"
        base = f"{self.base_url}/es/alquiler/{section}/{location}/todas-las-zonas/l"
        qs = self.qs(query)
        return [f"{base}{qs}" if p == 1 else f"{base}/{p}{qs}" for p in range(1, params.max_pages + 1)]
