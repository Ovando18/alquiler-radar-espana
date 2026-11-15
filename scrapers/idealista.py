"""Coletor Idealista (idealista.com) — maior portal imobiliário da Espanha.

Idealista usa DataDome: em cloud quase sempre exige SCRAPERAPI_KEY/ZENROWS_API_KEY.
Os filtros são codificados no caminho: /alquiler-viviendas/{local}/con-{filtros}/pagina-N.htm
"""

from __future__ import annotations

from utils.locations import portal_slug

from .base import CONTRACT_TEMP, BaseScraper, SearchParams

_ROOMS = {0: "estudios", 1: "de-un-dormitorio", 2: "de-dos-dormitorios",
          3: "de-tres-dormitorios", 4: "de-cuatro-cinco-habitaciones-o-mas"}
_BATHS = {1: "un-bano", 2: "dos-banos", 3: "tres-banos-o-mas"}
_TYPES = {"Piso / Apartamento": "pisos", "Ático": "aticos", "Dúplex": "duplex",
          "Casa / Chalet": "chalets", "Estudio": "estudios"}
_EXTRAS = {"Amueblado": "amueblados", "Ascensor": "ascensor", "Aire acondicionado": "aire-acondicionado",
           "Terraza / Balcón": "terraza", "Garaje / Parking": "garaje", "Piscina": "piscina"}


class IdealistaScraper(BaseScraper):
    name = "Idealista"
    key = "idealista"
    base_url = "https://www.idealista.com"
    listing_href_pattern = r"idealista\.com/inmueble/\d+"
    selectors = {
        "card": "article.item",
        "link": "a.item-link",
        "title": "a.item-link",
        "price": ".item-price",
        "details": ".item-detail",
        "description": ".item-description",
    }

    def build_urls(self, params: SearchParams) -> list[str]:
        section = "alquiler-habitacion" if params.property_type == "Habitación" else "alquiler-viviendas"
        location = portal_slug("idealista", params.city, f"{params.city_slug}-{params.province_slug}")

        filters: list[str] = []
        if params.price_max:
            filters.append(f"precio-hasta_{params.price_max}")
        if params.price_min:
            filters.append(f"precio-desde_{params.price_min}")
        if params.property_type in _TYPES:
            filters.append(_TYPES[params.property_type])
        filters += [_ROOMS[b] for b in sorted(params.bedrooms) if b in _ROOMS and params.property_type != "Habitación"]
        if params.min_bathrooms in _BATHS:
            filters.append(_BATHS[params.min_bathrooms])
        filters += [_EXTRAS[e] for e in params.extras if e in _EXTRAS]
        if params.contract == CONTRACT_TEMP:
            filters.append("alquiler-de-temporada")

        path = f"{self.base_url}/{section}/{location}/"
        if filters:
            path += "con-" + ",".join(dict.fromkeys(filters)) + "/"
        return [path if p == 1 else f"{path}pagina-{p}.htm" for p in range(1, params.max_pages + 1)]
