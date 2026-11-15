"""
Hierarquia geográfica da Espanha: Comunidade Autónoma -> Província -> Município.

Cada município traz uma referência aproximada de aluguel em €/m²/mês (mercado 2025-26),
usada pelo modo demonstração e como referência de mercado nos KPIs. Não é dado oficial.
"""

from __future__ import annotations

import re
import unicodedata

# {Comunidad: {Provincia: {Municipio: €/m² de referência}}}
LOCATIONS: dict[str, dict[str, dict[str, float]]] = {
    "Andalucía": {
        "Almería": {"Almería": 9.0, "Roquetas de Mar": 8.0, "El Ejido": 7.0, "Mojácar": 9.5},
        "Cádiz": {"Cádiz": 13.0, "Jerez de la Frontera": 8.5, "Algeciras": 8.0, "San Fernando": 8.5,
                  "El Puerto de Santa María": 10.5, "Chiclana de la Frontera": 10.0},
        "Córdoba": {"Córdoba": 8.5, "Lucena": 6.0, "Puente Genil": 5.5},
        "Granada": {"Granada": 10.0, "Motril": 7.5, "Armilla": 8.0, "Almuñécar": 9.0},
        "Huelva": {"Huelva": 8.0, "Lepe": 7.0, "Punta Umbría": 9.5},
        "Jaén": {"Jaén": 6.0, "Linares": 5.0, "Úbeda": 5.5},
        "Málaga": {"Málaga": 14.5, "Marbella": 17.5, "Fuengirola": 14.5, "Torremolinos": 15.0,
                   "Benalmádena": 14.0, "Estepona": 14.0, "Mijas": 13.5, "Vélez-Málaga": 10.5,
                   "Nerja": 13.0, "Ronda": 8.5},
        "Sevilla": {"Sevilla": 12.5, "Dos Hermanas": 8.5, "Alcalá de Guadaíra": 8.0,
                    "Mairena del Aljarafe": 9.0, "Utrera": 6.5},
    },
    "Aragón": {
        "Huesca": {"Huesca": 8.0, "Jaca": 10.0, "Monzón": 6.5},
        "Teruel": {"Teruel": 7.0, "Alcañiz": 6.0},
        "Zaragoza": {"Zaragoza": 10.5, "Calatayud": 6.0, "Utebo": 8.5},
    },
    "Principado de Asturias": {
        "Asturias": {"Oviedo": 9.5, "Gijón": 10.5, "Avilés": 8.0, "Llanes": 10.0},
    },
    "Illes Balears": {
        "Illes Balears": {"Palma de Mallorca": 17.5, "Ibiza / Eivissa": 25.0, "Manacor": 12.0,
                          "Calvià": 18.0, "Mahón / Maó": 13.0, "Ciutadella": 13.0, "Santa Eulària des Riu": 22.0},
    },
    "Canarias": {
        "Las Palmas": {"Las Palmas de Gran Canaria": 13.0, "Telde": 10.0, "San Bartolomé de Tirajana": 15.0,
                       "Arrecife": 12.0, "Puerto del Rosario": 11.0},
        "Santa Cruz de Tenerife": {"Santa Cruz de Tenerife": 12.0, "San Cristóbal de La Laguna": 11.5,
                                   "Adeje": 17.0, "Arona": 15.0, "Puerto de la Cruz": 12.0},
    },
    "Cantabria": {
        "Cantabria": {"Santander": 11.0, "Torrelavega": 7.5, "Castro-Urdiales": 9.5, "Laredo": 10.0},
    },
    "Castilla-La Mancha": {
        "Albacete": {"Albacete": 7.5, "Hellín": 5.0},
        "Ciudad Real": {"Ciudad Real": 6.5, "Puertollano": 5.0, "Tomelloso": 5.0},
        "Cuenca": {"Cuenca": 6.5},
        "Guadalajara": {"Guadalajara": 9.0, "Azuqueca de Henares": 8.5},
        "Toledo": {"Toledo": 8.5, "Talavera de la Reina": 6.0, "Illescas": 8.0, "Seseña": 8.0},
    },
    "Castilla y León": {
        "Ávila": {"Ávila": 6.5},
        "Burgos": {"Burgos": 8.5, "Miranda de Ebro": 6.5, "Aranda de Duero": 6.5},
        "León": {"León": 7.5, "Ponferrada": 6.0},
        "Palencia": {"Palencia": 7.0},
        "Salamanca": {"Salamanca": 9.5},
        "Segovia": {"Segovia": 8.5},
        "Soria": {"Soria": 7.0},
        "Valladolid": {"Valladolid": 9.0, "Laguna de Duero": 7.5, "Medina del Campo": 6.0},
        "Zamora": {"Zamora": 6.0},
    },
    "Cataluña": {
        "Barcelona": {"Barcelona": 23.0, "L'Hospitalet de Llobregat": 17.5, "Badalona": 15.5,
                      "Sabadell": 13.0, "Terrassa": 12.5, "Mataró": 13.0, "Sant Cugat del Vallès": 17.0,
                      "Castelldefels": 17.5, "Sitges": 18.0, "Granollers": 12.5, "Cornellà de Llobregat": 16.0},
        "Girona": {"Girona": 12.5, "Figueres": 9.0, "Lloret de Mar": 11.0, "Blanes": 10.5},
        "Lleida": {"Lleida": 8.5, "Tàrrega": 6.5},
        "Tarragona": {"Tarragona": 11.0, "Reus": 9.0, "Salou": 12.0, "Cambrils": 11.5, "Tortosa": 7.0},
    },
    "Comunitat Valenciana": {
        "Alicante": {"Alicante / Alacant": 12.0, "Elche / Elx": 9.5, "Benidorm": 13.5, "Torrevieja": 10.5,
                     "Orihuela": 9.0, "San Vicente del Raspeig": 9.5, "Santa Pola": 10.5, "Dénia": 11.5,
                     "Jávea / Xàbia": 12.0, "Altea": 12.5, "Villajoyosa": 10.5, "Elda": 6.5,
                     "Alcoy / Alcoi": 6.5, "Crevillent": 7.0, "Calpe / Calp": 12.0},
        "Castellón": {"Castellón de la Plana": 8.5, "Vila-real": 7.0, "Benicàssim": 10.5,
                      "Peñíscola": 10.0, "Vinaròs": 8.0},
        "Valencia": {"Valencia": 14.0, "Torrent": 9.5, "Gandía": 9.5, "Paterna": 10.5, "Sagunto": 8.5,
                     "Burjassot": 10.0, "Mislata": 11.0, "Alzira": 7.5, "Cullera": 9.0, "Xirivella": 10.0},
    },
    "Extremadura": {
        "Badajoz": {"Badajoz": 7.0, "Mérida": 6.5, "Don Benito": 5.0},
        "Cáceres": {"Cáceres": 7.0, "Plasencia": 6.0},
    },
    "Galicia": {
        "A Coruña": {"A Coruña": 10.5, "Santiago de Compostela": 10.5, "Ferrol": 7.0},
        "Lugo": {"Lugo": 7.0},
        "Ourense": {"Ourense": 7.0},
        "Pontevedra": {"Vigo": 10.5, "Pontevedra": 9.0, "Sanxenxo": 10.0},
    },
    "Comunidad de Madrid": {
        "Madrid": {"Madrid": 21.0, "Alcalá de Henares": 12.5, "Alcobendas": 16.5, "Getafe": 13.5,
                   "Leganés": 13.0, "Móstoles": 12.5, "Fuenlabrada": 12.0, "Alcorcón": 13.0,
                   "Pozuelo de Alarcón": 17.0, "Las Rozas de Madrid": 15.5, "Majadahonda": 15.5,
                   "Torrejón de Ardoz": 12.5, "San Sebastián de los Reyes": 15.0, "Boadilla del Monte": 15.0,
                   "Rivas-Vaciamadrid": 13.5, "Parla": 11.0},
    },
    "Región de Murcia": {
        "Murcia": {"Murcia": 8.5, "Cartagena": 8.5, "Lorca": 6.0, "Molina de Segura": 7.0,
                   "San Javier": 9.0, "Águilas": 8.5},
    },
    "Comunidad Foral de Navarra": {
        "Navarra": {"Pamplona / Iruña": 11.5, "Tudela": 7.5, "Barañáin": 10.0},
    },
    "País Vasco": {
        "Álava": {"Vitoria-Gasteiz": 12.0},
        "Bizkaia": {"Bilbao": 14.0, "Getxo": 14.5, "Barakaldo": 11.5, "Portugalete": 11.0},
        "Gipuzkoa": {"San Sebastián / Donostia": 18.5, "Irun": 13.0, "Zarautz": 15.0, "Eibar": 10.5},
    },
    "La Rioja": {
        "La Rioja": {"Logroño": 8.5, "Calahorra": 6.0},
    },
    "Ceuta": {"Ceuta": {"Ceuta": 10.0}},
    "Melilla": {"Melilla": {"Melilla": 9.5}},
}
DEFAULT_COMMUNITY = "Comunitat Valenciana"
DEFAULT_PROVINCE = "Alicante"
DEFAULT_CITY = "Elche / Elx"

# Bairros/zonas de referência (usados nas sugestões de zona e no modo demonstração)
NEIGHBORHOODS: dict[str, list[str]] = {
    "Madrid": ["Centro", "Salamanca", "Chamberí", "Retiro", "Chamartín", "Arganzuela", "Tetuán",
               "Moncloa-Aravaca", "Carabanchel", "Usera", "Latina", "Ciudad Lineal", "Hortaleza"],
    "Barcelona": ["Eixample", "Gràcia", "Sants-Montjuïc", "Sant Martí", "Les Corts", "Sarrià-Sant Gervasi",
                  "Ciutat Vella", "Horta-Guinardó", "Sant Andreu", "Nou Barris", "Poblenou"],
    "Valencia": ["Ciutat Vella", "Ruzafa", "Benimaclet", "El Cabanyal", "Campanar", "Patraix",
                 "Algirós", "L'Eixample", "Extramurs", "Malilla"],
    "Alicante / Alacant": ["Centro", "Playa de San Juan", "Albufereta", "Benalúa", "Carolinas",
                           "San Blas", "Ensanche Diputación", "Garbinet", "Vistahermosa", "Cabo de las Huertas"],
    "Elche / Elx": ["Centro", "Altabix", "Carrús", "El Pla", "Raval", "Corazón de Jesús", "Arenales del Sol",
                    "La Marina", "Sector V", "Ciudad Jardín", "El Toscar", "Torrellano"],
    "Málaga": ["Centro Histórico", "Soho", "El Palo", "Pedregalejo", "Teatinos", "Huelin", "La Malagueta",
               "Carretera de Cádiz", "Ciudad Jardín", "El Limonar"],
    "Sevilla": ["Casco Antiguo", "Triana", "Nervión", "Los Remedios", "Macarena", "Bellavista",
                "Sevilla Este", "Alameda", "Santa Cruz"],
    "Bilbao": ["Abando", "Indautxu", "Deusto", "Casco Viejo", "Santutxu", "Basurto"],
    "Zaragoza": ["Centro", "Delicias", "Actur", "Universidad", "Casco Histórico", "San José"],
}
GENERIC_ZONES = ["Centro", "Casco Antiguo", "Ensanche", "Zona Norte", "Zona Sur", "Zona Universitaria",
                 "Zona Playa", "Barrio Nuevo", "Estación", "Residencial Este"]

# Slugs que fogem da regra geral, por portal.
PORTAL_SLUG_OVERRIDES: dict[str, dict[str, str]] = {
    "idealista": {
        "Madrid": "madrid-madrid",
        "Barcelona": "barcelona-barcelona",
        "Valencia": "valencia-valencia",
        "Sevilla": "sevilla-sevilla",
        "Málaga": "malaga-malaga",
        "Alicante / Alacant": "alicante-alacant-alicante",
        "Elche / Elx": "elche-elx-alicante",
        "San Sebastián / Donostia": "donostia-san-sebastian-guipuzcoa",
        "Palma de Mallorca": "palma-de-mallorca-balears-illes",
    },
    "fotocasa": {"Alicante / Alacant": "alicante-alacant", "Elche / Elx": "elche-elx",
                 "San Sebastián / Donostia": "donostia-san-sebastian"},
    "habitaclia": {"Elche / Elx": "elche_elx", "Alicante / Alacant": "alicante"},
    "pisos": {"Elche / Elx": "elche_elx", "Alicante / Alacant": "alicante_alacant"},
    "milanuncios": {"Elche / Elx": "elche_elx"},
}


def _slugify(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def communities() -> list[str]:
    return sorted(LOCATIONS)


def provinces(community: str) -> list[str]:
    return sorted(LOCATIONS.get(community, {}))


def cities(community: str, province: str) -> list[str]:
    data = LOCATIONS.get(community, {}).get(province, {})
    return sorted(data, key=lambda c: (-data[c], c))  # mais caras (maiores) primeiro


def rent_reference(community: str, province: str, city: str) -> float:
    return LOCATIONS.get(community, {}).get(province, {}).get(city, 9.0)


def zones(city: str) -> list[str]:
    return NEIGHBORHOODS.get(city, GENERIC_ZONES)


def portal_slug(portal: str, city: str, default: str) -> str:
    return PORTAL_SLUG_OVERRIDES.get(portal, {}).get(city, default or _slugify(city))


def find_city(name: str) -> tuple[str, str, str] | None:
    """Busca reversa: nome do município -> (comunidade, província, município)."""
    target = _slugify(name)
    for com, provs in LOCATIONS.items():
        for prov, cits in provs.items():
            for city in cits:
                if _slugify(city) == target or target in _slugify(city).split("-"):
                    return com, prov, city
    return None
