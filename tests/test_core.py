"""Testes rápidos do núcleo (sem rede). Execute: python -m pytest -q"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bs4 import BeautifulSoup  # noqa: E402

from scrapers import SCRAPERS, SearchParams  # noqa: E402
from scrapers.base import parse_baths, parse_m2, parse_number, parse_price, parse_rooms, slugify  # noqa: E402
from utils import demo, exporter  # noqa: E402
from utils.locations import LOCATIONS, cities, find_city, provinces  # noqa: E402

PARAMS = SearchParams(community="Comunitat Valenciana", province="Alicante", city="Elche / Elx",
                      bedrooms=(2, 3), min_bathrooms=1, price_min=500, price_max=1500)


def test_number_parsing():
    assert parse_number("1.250 €") == 1250
    assert parse_number("1.250,50") == 1250.5
    assert parse_number("950,00") == 950
    assert parse_price("Precio: 1.100 €/mes") == 1100
    assert parse_price("3 €") is None  # ruído
    assert parse_m2("85 m² · 3 hab.") == 85
    assert parse_rooms("Piso de 3 habitaciones") == 3
    assert parse_rooms("Estudio luminoso") == 0
    assert parse_baths("2 baños") == 2


def test_slugify():
    assert slugify("Elche / Elx") == "elche-elx"
    assert slugify("L'Hospitalet de Llobregat") == "l-hospitalet-de-llobregat"
    assert PARAMS.city_short_slug == "elche"


def test_locations():
    assert "Alicante" in provinces("Comunitat Valenciana")
    assert "Elche / Elx" in cities("Comunitat Valenciana", "Alicante")
    assert len(LOCATIONS) == 19
    assert find_city("Elx") == ("Comunitat Valenciana", "Alicante", "Elche / Elx")


def test_all_portals_build_urls():
    for key, cls in SCRAPERS.items():
        scraper = cls()
        if scraper.supports(PARAMS):
            urls = scraper.build_urls(PARAMS)
            assert urls and urls[0].startswith("https://"), key


def test_selector_and_generic_parsing():
    html = """<html><body>
      <article class="item"><a class="item-link" href="/inmueble/123/">Piso en Altabix</a>
        <span class="item-price">950 €/mes</span><span class="item-detail">3 hab.</span>
        <span class="item-detail">90 m²</span></article>
    </body></html>"""
    scraper = SCRAPERS["idealista"]()
    items = scraper.parse(html, PARAMS)
    assert len(items) == 1
    li = items[0]
    assert (li.price, li.size_m2, li.bedrooms) == (950, 90, 3)
    assert li.url == "https://www.idealista.com/inmueble/123/"

    generic = scraper.parse_generic(BeautifulSoup(html.replace('class="item"', ""), "lxml"), PARAMS)
    assert generic and generic[0].price == 950


def test_demo_respects_filters_and_exports():
    items = []
    for key, cls in SCRAPERS.items():
        s = cls()
        if s.supports(PARAMS):
            items += demo.generate(PARAMS, s)
    assert items
    assert all(500 <= i.price <= 1500 for i in items)
    assert all(i.bedrooms in (2, 3) for i in items)
    assert all(i.source == "demo" for i in items)

    import pandas as pd

    df = pd.DataFrame([i.to_dict() for i in items])
    assert exporter.to_csv(df)[:3] == b"\xef\xbb\xbf"
    assert exporter.to_xlsx(df, {"Municipio": "Elche"})[:2] == b"PK"
