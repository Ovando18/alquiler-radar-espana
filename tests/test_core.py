"""Testes da lógica do assistente (sem rede, sem Streamlit). Execute: python -m pytest -q"""

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import access, checklist, costs, references  # noqa: E402
from core.filters import CONTRACT_LONG, CONTRACT_TEMP, SearchFilters, describe  # noqa: E402
from core.locations import LOCATIONS, cities, provinces  # noqa: E402
from core.portals import PORTALS, available_portals, build_link  # noqa: E402

VALENCIA = SearchFilters(community="Comunitat Valenciana", province="Valencia", city="Valencia",
                         bedrooms=(2,), price_min=800, price_max=1200, extras=("Amueblado",))
ELCHE = SearchFilters(community="Comunitat Valenciana", province="Alicante", city="Elche / Elx")


# --- Etapa 1: sem coleta -------------------------------------------------------------
def test_no_paid_proxy_or_impersonation():
    root = Path(__file__).resolve().parents[1]
    sources = [p.read_text(encoding="utf-8") for p in root.glob("**/*.py") if "tests" not in p.parts]
    sources.append((root / "requirements.txt").read_text())
    for word in ("curl_cffi", "scraperapi", "zenrows"):  # sem proxy pago nem impersonação
        assert not any(word.lower() in s.lower() for s in sources), word


# --- Etapas 2 e 3: links e cobertura ---------------------------------------------------
def test_unconfirmed_portals_open_home_and_list_every_filter():
    for portal in available_portals(VALENCIA):
        link = build_link(portal, VALENCIA)
        if portal.build is None:
            assert link.url == portal.home_url and not link.prefilled
            assert link.manual == list(describe(VALENCIA).values())


def test_describe_lists_only_active_filters():
    d = describe(VALENCIA)
    assert set(d) == {"cidade", "quartos", "preco_min", "preco_max", "extra:Amueblado"}
    assert "Valencia" in d["cidade"]


def test_coverage_hides_mid_term_portals_where_they_do_not_work():
    names = lambda f: {p.name for p in available_portals(f)}  # noqa: E731
    assert "Spotahome" in names(VALENCIA)
    assert "Spotahome" not in names(ELCHE)
    long_valencia = SearchFilters(**{**VALENCIA.__dict__, "contract": CONTRACT_LONG})
    assert "HousingAnywhere" not in names(long_valencia)
    assert len(available_portals(ELCHE)) == len(PORTALS) - 2


# --- Etapa 4: referência só com fonte -------------------------------------------------
def test_reference_requires_source_url_and_date(tmp_path):
    f = tmp_path / "ref.json"
    f.write_text(json.dumps({"cidades": {
        "Valencia": {"valor_m2": 14.1, "fonte": "Fonte X", "url": "https://exemplo.org", "data": "2026-11"},
        "Madrid": {"valor_m2": 20.0, "fonte": "Fonte Y", "url": "https://exemplo.org"},  # sem data
        "Sevilla": {"valor_m2": 12.0, "fonte": "", "url": "https://exemplo.org", "data": "2026-11"},
        "Bilbao": {"valor_m2": 15.0, "fonte": "Z", "url": "http://inseguro.org", "data": "2026-11"},
    }}), encoding="utf-8")
    refs = references.load(f)
    assert set(refs) == {"Valencia"}


def test_shipped_reference_file_shows_nothing_yet():
    assert references.load() == {}


def test_locations_have_no_prices():
    assert len(LOCATIONS) == 19
    assert "Elche / Elx" in cities("Comunitat Valenciana", "Alicante")
    assert "Valencia" in provinces("Comunitat Valenciana")
    assert all(isinstance(c, list) for p in LOCATIONS.values() for c in p.values())


# --- Etapa 5: calculadora -------------------------------------------------------------
def test_cost_defaults_follow_contract():
    assert costs.default_inputs(CONTRACT_LONG, 1000).deposit_months == 1
    assert costs.default_inputs(CONTRACT_TEMP, 1000).deposit_months == 2


def test_cost_totals():
    inp = costs.CostInputs(rent=1000, months_upfront=1, deposit_months=1, extra_guarantee_months=2,
                           agency_fee=0, utilities_setup=150)
    total, refundable, sunk = costs.totals(costs.compute(inp))
    assert (total, refundable, sunk) == (4150, 3000, 1150)


def test_cost_warnings():
    inp = costs.CostInputs(rent=1000, extra_guarantee_months=3, agency_fee=500)
    assert len(costs.warnings(inp, CONTRACT_LONG)) == 2
    assert costs.warnings(inp, CONTRACT_TEMP) == []


# --- Etapa 6: checklist ---------------------------------------------------------------
def test_checklist_ids_unique():
    ids = checklist.all_ids()
    assert len(ids) == len(set(ids)) and len(ids) >= 10


# --- Etapa 7: acesso ------------------------------------------------------------------
CODES = access.parse_codes({
    "ABCD-1234": {"validade": "2027-01-31", "nome": "Maria"},
    "efgh-5678": date(2026, 12, 1),                # data nativa do TOML, minúsculas
    "SEM-DATA": {"nome": "Inválido"},              # ignorado
    "DATA-RUIM": {"validade": "31/01/2027"},       # ignorado
})


def test_access_valid_until_end_of_day():
    r = access.check_code(" abcd-1234 ", CODES, today=date(2027, 1, 31))
    assert r.ok and r.label == "Maria"
    assert not access.check_code("ABCD-1234", CODES, today=date(2027, 2, 1)).ok


def test_access_rejections():
    assert access.check_code("EFGH-5678", CODES, today=date(2026, 12, 22)).reason == "expirado"
    assert access.check_code("NAO-EXISTE", CODES, today=date(2026, 12, 22)).reason == "invalido"
    assert access.check_code("", CODES).reason == "vazio"
    assert access.check_code("SEM-DATA", CODES).reason == "invalido"
    assert access.check_code("ABCD-1234", []).reason == "sem-config"


def test_no_real_codes_in_repository():
    root = Path(__file__).resolve().parents[1]
    assert not (root / ".streamlit" / "secrets.toml").exists() or ".streamlit/secrets.toml" in (
        root / ".gitignore").read_text()


# --- Idealista: formato confirmado com os links do usuário ----------------------------
IDEALISTA_ELCHE = ("https://www.idealista.com/pt/alquiler-viviendas/elche-elx-alicante/con-precio-hasta_1500,"
                   "precio-desde_500,de-dos-dormitorios,de-tres-dormitorios,de-cuatro-cinco-habitaciones-o-mas/"
                   "?ordenado-por=precios-asc")
IDEALISTA_MADRID = IDEALISTA_ELCHE.replace("elche-elx-alicante", "madrid-madrid")


def _idealista():
    return next(p for p in PORTALS if p.key == "idealista")


def test_idealista_reproduces_user_links_exactly():
    elche = SearchFilters(community="Comunitat Valenciana", province="Alicante", city="Elche / Elx",
                          bedrooms=(2, 3, 4), price_min=500, price_max=1500)
    madrid = SearchFilters(**{**elche.__dict__, "community": "Comunidad de Madrid", "province": "Madrid",
                              "city": "Madrid"})
    link = build_link(_idealista(), elche)
    assert link.prefilled and link.url == IDEALISTA_ELCHE and link.manual == []
    assert build_link(_idealista(), madrid).url == IDEALISTA_MADRID


def test_idealista_keeps_unconfirmed_filters_manual():
    f = SearchFilters(community="Comunidad de Madrid", province="Madrid", city="Madrid",
                      bedrooms=(1, 2), price_min=500, price_max=1500, extras=("Amueblado",), min_bathrooms=1)
    link = build_link(_idealista(), f)
    assert link.prefilled
    assert "dormitorio" not in link.url  # 1 quarto não confirmado: nenhum quarto vai na URL
    assert any("Quartos" in m for m in link.manual)
    assert any("Amueblado" in m for m in link.manual) and any("Banheiros" in m for m in link.manual)


def test_idealista_unconfirmed_city_opens_home():
    link = build_link(_idealista(), VALENCIA)
    assert not link.prefilled and link.url == "https://www.idealista.com/" and link.note


# --- Teste de coleta (Pisos.com) ------------------------------------------------------
from core import extract, fetch  # noqa: E402


def test_fetch_only_accepts_pisos_https():
    assert fetch.check_url("https://www.pisos.com/qualquer/") == ""
    assert fetch.check_url("http://www.pisos.com/") != ""
    assert fetch.check_url("https://www.idealista.com/") != ""
    assert fetch.check_url("https://pisos.com.evil.example/") != ""


def test_block_detection():
    assert fetch.looks_blocked(403, "x" * 5000)
    assert fetch.looks_blocked(200, "<html>captcha-delivery" + "x" * 5000)
    assert fetch.looks_blocked(200, "<html></html>")
    assert fetch.looks_blocked(200, "<html>" + "anúncios " * 500) == ""


GENERIC_HTML = """<html><body>
<nav><a href="/">Início</a> <a href="/ayuda/">Ajuda</a></nav>
<div><a href="/anuncio-b/">Piso luminoso centro</a><p>1.250 € · 85 m² · 3 habs. · 2 baños</p></div>
<div><a href="/anuncio-a/">Estudio reformado</a><p>690 € · 35 m² · 1 baño</p></div>
<div><a href="https://outro-site.example/x/">Externo</a><p>500 €</p></div>
</body></html>"""


def test_generic_extraction_sorted_by_price():
    items, method = extract.extract(GENERIC_HTML, "https://www.pisos.com/busca/")
    assert method == "leitura genérica dos links"
    assert [x.price for x in items] == [690, 1250]
    assert items[0].url == "https://www.pisos.com/anuncio-a/"
    assert (items[1].size_m2, items[1].bedrooms, items[1].bathrooms) == (85, 3, 2)


def test_json_ld_extraction_preferred():
    html = """<script type="application/ld+json">{"@type":"ItemList","itemListElement":[
      {"item":{"@type":"Apartment","name":"Piso A","url":"/a/","offers":{"price":980},"floorSize":{"value":70}}},
      {"item":{"@type":"Apartment","name":"Piso B","url":"/b/","offers":{"price":750}}}]}</script>"""
    items, method = extract.extract(html, "https://www.pisos.com/busca/")
    assert method.startswith("dados estruturados")
    assert [x.title for x in items] == ["Piso B", "Piso A"] and items[1].size_m2 == 70
