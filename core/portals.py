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

# Montador: recebe os filtros e devolve (url, chaves de describe() que a URL já aplica)
Builder = Callable[[SearchFilters], tuple[str, set[str]]]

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


MID_TERM = (CONTRACT_ANY, CONTRACT_TEMP)

PORTALS: list[Portal] = [
    Portal("idealista", "Idealista", "https://www.idealista.com/", "Toda a Espanha"),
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
    if portal.build is None:
        return PortalLink(portal, portal.home_url, prefilled=False, manual=list(wanted.values()))
    url, applied = portal.build(f)
    manual = [text for key, text in wanted.items() if key not in applied]
    return PortalLink(portal, url, prefilled=True, manual=manual)
