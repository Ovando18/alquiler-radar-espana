"""Registro central dos coletores. Para adicionar um portal, crie a classe e registre aqui."""

from .base import (
    CONTRACT_TYPES,
    EXTRAS,
    PROPERTY_TYPES,
    BaseScraper,
    BlockedError,
    Listing,
    ScraperError,
    SearchParams,
)
from .fotocasa import FotocasaScraper
from .habitaclia import HabitacliaScraper
from .housinganywhere import HousingAnywhereScraper
from .idealista import IdealistaScraper
from .milanuncios import MilanunciosScraper
from .pisos import PisosScraper
from .spotahome import SpotahomeScraper
from .yaencontre import YaencontreScraper

SCRAPERS: dict[str, type[BaseScraper]] = {
    cls.key: cls
    for cls in (
        IdealistaScraper,
        FotocasaScraper,
        HabitacliaScraper,
        PisosScraper,
        YaencontreScraper,
        MilanunciosScraper,
        SpotahomeScraper,
        HousingAnywhereScraper,
    )
}

__all__ = [
    "SCRAPERS", "BaseScraper", "BlockedError", "ScraperError", "Listing", "SearchParams",
    "PROPERTY_TYPES", "CONTRACT_TYPES", "EXTRAS",
]
