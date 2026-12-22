"""
Portais oficiais e montagem do link de busca de cada um.

Regra do projeto: nenhum formato de URL é inventado. Um portal só ganha um montador
(``build``) depois que o formato for confirmado com um link real copiado do navegador.
Sem montador, o botão abre a página inicial do portal e TODOS os filtros aparecem
na lista "aplique à mão".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from .filters import CONTRACT_ANY, CONTRACT_TEMP, SearchFilters, describe

# Montador: recebe os filtros e devolve (url, chaves de describe() que a URL já aplica),
# ou None quando não sabe montar para aqueles filtros (ex.: cidade não confirmada).
Builder = Callable[[SearchFilters], Optional[tuple[str, set[str]]]]

# Cidades em que os portais de média temporada atuam. Lista conservadora, a confirmar
# no site de cada portal; cidade fora da lista = portal escondido.
MID_TERM_CITIES = frozenset({"Madrid", "Barcelona", "Valencia", "Sevilla", "Málaga"})


@dataclass(frozen=True)
class Portal:
    key: str
    name: str
    home_url: str
    scope: str
    cities: Optional[frozenset[str]] = None  # None = atua em toda a Espanha
    contracts: Optional[tuple[str, ...]] = None  # None = todas as modalidades
    build: Optional[Builder] = None

    def covers(self, f: SearchFilters) -> bool:
        if self.cities is not None and f.city not in self.cities:
            return False
        if self.contracts is not None and f.contract not in self.contracts:
            return False
        return True


@dataclass
class PortalLink:
    portal: Portal
    url: str
    prefilled: bool
    manual: list[str] = field(default_factory=list)  # filtros para aplicar à mão
    note: str = ""  # por que o link não veio pré-preenchido


MID_TERM = (CONTRACT_ANY, CONTRACT_TEMP)


# --------------------------------------------------------------------------- #
# Idealista — formato confirmado com links reais do usuário (22/12/2026):
#   /pt/alquiler-viviendas/elche-elx-alicante/con-precio-hasta_1500,precio-desde_500,
#   de-dos-dormitorios,de-tres-dormitorios,de-cuatro-cinco-habitaciones-o-mas/?ordenado-por=precios-asc
#   /pt/alquiler-viviendas/madrid-madrid/con-...(mesmos filtros)
# Só entram na URL os pedaços vistos nesses links. Cidade ou filtro não confirmado
# continua na lista "aplique à mão".
# --------------------------------------------------------------------------- #
IDEALISTA_LOCATIONS = {  # município do painel -> trecho de localização confirmado
    "Elche / Elx": "elche-elx-alicante",
    "Madrid": "madrid-madrid",
}
IDEALISTA_ROOMS = {  # quartos confirmados; 0 (estúdio) e 1 ainda não
    2: "de-dos-dormitorios",
    3: "de-tres-dormitorios",
    4: "de-cuatro-cinco-habitaciones-o-mas",
}


def build_idealista(f: SearchFilters) -> Optional[tuple[str, set[str]]]:
    location = IDEALISTA_LOCATIONS.get(f.city)
    if location is None:
        return None
    parts: list[str] = []
    applied = {"cidade"}
    if f.price_max:
        parts.append(f"precio-hasta_{f.price_max}")
        applied.add("preco_max")
    if f.price_min:
        parts.append(f"precio-desde_{f.price_min}")
        applied.add("preco_min")
    # Quartos só vão na URL se TODOS os escolhidos forem confirmados; aplicar só parte
    # deles esconderia anúncios que você pediu para ver.
    if f.bedrooms and all(b in IDEALISTA_ROOMS for b in f.bedrooms):
        parts += [IDEALISTA_ROOMS[b] for b in sorted(f.bedrooms)]
        applied.add("quartos")
    if not parts:
        return None  # URL sem filtros não foi vista nos exemplos
    url = (f"https://www.idealista.com/pt/alquiler-viviendas/{location}/con-{','.join(parts)}/"
           "?ordenado-por=precios-asc")
    return url, applied

PORTALS: list[Portal] = [
    Portal("idealista", "Idealista", "https://www.idealista.com/", "Toda a Espanha", build=build_idealista),
    Portal("fotocasa", "Fotocasa", "https://www.fotocasa.es/", "Toda a Espanha"),
    Portal("habitaclia", "Habitaclia", "https://www.habitaclia.com/", "Toda a Espanha (mais forte na Catalunha)"),
    Portal("pisos", "Pisos.com", "https://www.pisos.com/", "Toda a Espanha"),
    Portal("yaencontre", "Yaencontre", "https://www.yaencontre.com/", "Toda a Espanha"),
    Portal("milanuncios", "Milanuncios", "https://www.milanuncios.com/", "Classificados, toda a Espanha"),
    Portal("spotahome", "Spotahome", "https://www.spotahome.com/", "Média temporada, cidades grandes",
           cities=MID_TERM_CITIES, contracts=MID_TERM),
    Portal("housinganywhere", "HousingAnywhere", "https://housinganywhere.com/",
           "Média temporada, cidades grandes", cities=MID_TERM_CITIES, contracts=MID_TERM),
]


def available_portals(f: SearchFilters) -> list[Portal]:
    return [p for p in PORTALS if p.covers(f)]


def build_link(portal: Portal, f: SearchFilters) -> PortalLink:
    wanted = describe(f)
    built = portal.build(f) if portal.build else None
    if built is None:
        note = ("Link com filtros ainda não confirmado para esta cidade ou combinação de filtros."
                if portal.build else "")
        return PortalLink(portal, portal.home_url, prefilled=False, manual=list(wanted.values()), note=note)
    url, applied = built
    manual = [text for key, text in wanted.items() if key not in applied]
    return PortalLink(portal, url, prefilled=True, manual=manual)
