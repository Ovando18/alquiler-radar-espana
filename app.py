"""
AlquilerRadar España — painel de pesquisa consolidada de aluguel em portais espanhóis.

Execução local:  streamlit run app.py
"""

from __future__ import annotations

import html
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout, as_completed
from dataclasses import dataclass, field
from datetime import datetime

import altair as alt
import pandas as pd
import streamlit as st

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # noqa: BLE001
    pass

from scrapers import CONTRACT_TYPES, EXTRAS, PROPERTY_TYPES, SCRAPERS, BlockedError, Listing, SearchParams
from scrapers.base import slugify
from utils import demo, exporter
from utils.locations import (
    DEFAULT_CITY,
    DEFAULT_COMMUNITY,
    DEFAULT_PROVINCE,
    cities,
    communities,
    provinces,
    rent_reference,
    zones,
)

# --------------------------------------------------------------------------- #
# Configuração
# --------------------------------------------------------------------------- #
st.set_page_config(
    page_title="AlquilerRadar España",
    page_icon=":material/travel_explore:",
    layout="wide",
    initial_sidebar_state="expanded",
)

SECRET_KEYS = ("SCRAPERAPI_KEY", "ZENROWS_API_KEY", "SCRAPER_PROXY_URL")
for _k in SECRET_KEYS:  # Streamlit Cloud: st.secrets -> variáveis de ambiente
    try:
        if _k in st.secrets and not os.getenv(_k):
            os.environ[_k] = str(st.secrets[_k])
    except Exception:  # noqa: BLE001 - sem secrets.toml localmente
        break

CACHE_TTL_SECONDS = 30 * 60
GLOBAL_TIMEOUT_SECONDS = 120
CARDS_PER_PAGE = 24

PALETTE = ["#AA151B", "#C9A227", "#334155", "#B45358", "#7C6A2E", "#64748B", "#0F766E", "#94A3B8"]
MODE_FALLBACK = "Real com fallback demo"
MODE_REAL = "Somente dados reais"
MODE_DEMO = "Somente demonstração"
BEDROOM_OPTIONS = {"Estudio (0)": 0, "1 hab.": 1, "2 hab.": 2, "3 hab.": 3, "4+ hab.": 4}
BATH_OPTIONS = {"Qualquer": 0, "1+": 1, "2+": 2, "3+": 3}
SORT_OPTIONS = {
    "Menor preço": ("price", True),
    "Maior preço": ("price", False),
    "Menor €/m²": ("price_m2", True),
    "Maior área": ("size_m2", False),
    "Mais quartos": ("bedrooms", False),
    "Portal (A-Z)": ("portal", True),
}

# --------------------------------------------------------------------------- #
# Estilo
# --------------------------------------------------------------------------- #
CSS = """
<style>
:root {
  --ar-red: #AA151B; --ar-red-dark: #8A1116; --ar-gold: #D4AF37; --ar-gold-soft: #F1BF00;
  --ar-bg: #F8F9FA; --ar-card: #FFFFFF; --ar-border: #E2E8F0; --ar-text: #1E293B; --ar-muted: #64748B;
}
.block-container { padding-top: 1.2rem; padding-bottom: 3rem; max-width: 1400px; }
.ar-flag { height: 5px; border-radius: 3px; margin-bottom: 1.1rem;
  background: linear-gradient(to bottom, var(--ar-red) 0 25%, var(--ar-gold-soft) 25% 75%, var(--ar-red) 75% 100%); }
.ar-header { display:flex; align-items:flex-end; justify-content:space-between; gap:1rem; flex-wrap:wrap;
  border-bottom: 1px solid var(--ar-border); padding-bottom: .9rem; margin-bottom: 1.2rem; }
.ar-header h1 { font-size: 1.85rem; font-weight: 700; color: var(--ar-text) !important; margin: 0; padding: 0; letter-spacing: -.02em; }
.ar-header .ar-accent { color: var(--ar-red); font-weight: 600; }
.ar-header p { color: var(--ar-muted); margin: .25rem 0 0 0; font-size: .95rem; }
.ar-chip { display:inline-block; padding: .18rem .6rem; border-radius: 999px; font-size: .75rem; font-weight: 600;
  border: 1px solid var(--ar-border); background: var(--ar-card); color: var(--ar-muted); margin-left:.35rem; }
.ar-chip.on { border-color: rgba(212,175,55,.6); color: #7C6A2E; background: #FFFBEB; }
.ar-chip.demo { border-color: rgba(170,21,27,.35); color: var(--ar-red); background: #FEF2F2; }
.ar-kpis { display:grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: .8rem; margin: .4rem 0 1rem; }
.ar-kpi { background: var(--ar-card); border: 1px solid var(--ar-border); border-top: 2px solid var(--ar-gold);
  border-radius: 10px; padding: .85rem 1rem; }
.ar-kpi .lbl { font-size: .74rem; text-transform: uppercase; letter-spacing: .06em; color: var(--ar-muted); font-weight: 600; }
.ar-kpi .val { font-size: 1.5rem; font-weight: 700; color: var(--ar-text); margin-top: .15rem; font-variant-numeric: tabular-nums; }
.ar-kpi .sub { font-size: .78rem; color: var(--ar-muted); margin-top: .1rem; }
.ar-kpi .sub b.up { color: var(--ar-red); } .ar-kpi .sub b.down { color: #0F766E; }
.ar-grid { display:grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: .9rem; }
.ar-card { background: var(--ar-card); border: 1px solid var(--ar-border); border-radius: 12px; overflow:hidden;
  display:flex; flex-direction:column; transition: box-shadow .15s ease, border-color .15s ease; }
.ar-card:hover { border-color: #CBD5E1; box-shadow: 0 4px 16px rgba(15,23,42,.06); }
.ar-card .img { height: 150px; background: #EEF2F6 center/cover no-repeat; position:relative; }
.ar-card .img.ph { display:flex; align-items:center; justify-content:center; color:#94A3B8; font-size:.8rem;
  background: linear-gradient(135deg, #F1F5F9, #E2E8F0); }
.ar-card .portal { position:absolute; top:.6rem; left:.6rem; background: rgba(255,255,255,.95); color: var(--ar-text);
  font-size:.7rem; font-weight:700; padding:.15rem .5rem; border-radius:6px; border:1px solid var(--ar-border); }
.ar-card .body { padding: .8rem .95rem .9rem; display:flex; flex-direction:column; gap:.35rem; flex:1; }
.ar-card .price { font-size: 1.25rem; font-weight: 700; color: var(--ar-text); font-variant-numeric: tabular-nums; }
.ar-card .price small { font-size: .78rem; color: var(--ar-muted); font-weight: 500; }
.ar-card .title { font-size: .9rem; color: var(--ar-text); line-height: 1.3; display:-webkit-box; -webkit-line-clamp:2;
  -webkit-box-orient:vertical; overflow:hidden; min-height: 2.35em; }
.ar-card .meta { font-size: .8rem; color: var(--ar-muted); }
.ar-card .tags { display:flex; flex-wrap:wrap; gap:.3rem; margin-top:.15rem; }
.ar-card .tag { font-size:.68rem; padding:.1rem .45rem; border-radius:5px; background:#F1F5F9; color:#475569; }
.ar-card .tag.gold { background:#FFFBEB; color:#7C6A2E; border:1px solid rgba(212,175,55,.45); }
.ar-card a.open { margin-top:auto; font-size:.82rem; font-weight:600; color: var(--ar-red); text-decoration:none; padding-top:.35rem; }
.ar-card a.open:hover { text-decoration: underline; }
.ar-empty { background: var(--ar-card); border: 1px dashed #CBD5E1; border-radius: 12px; padding: 2.2rem; text-align:center; color: var(--ar-muted); }
.ar-empty h3 { color: var(--ar-text); margin-bottom: .3rem; font-size: 1.15rem; }
section[data-testid="stSidebar"] { border-right: 1px solid var(--ar-border); }
section[data-testid="stSidebar"] h3 { font-size: .78rem !important; text-transform: uppercase; letter-spacing: .07em;
  color: var(--ar-muted) !important; margin: 1rem 0 .2rem !important; padding: 0 !important; }
.stTabs [data-baseweb="tab-list"] { gap: 1.2rem; border-bottom: 1px solid var(--ar-border); }
.stTabs [aria-selected="true"] { color: var(--ar-red) !important; }
.ar-foot { color: var(--ar-muted); font-size: .76rem; margin-top: 2rem; border-top: 1px solid var(--ar-border); padding-top: .8rem; }
</style>
"""


# --------------------------------------------------------------------------- #
# Estado de sessão / sidebar
# --------------------------------------------------------------------------- #
def _init_state() -> None:
    defaults = {
        "community": DEFAULT_COMMUNITY,
        "province": DEFAULT_PROVINCE,
        "city": DEFAULT_CITY,
        "zone": "",
        "ptype": "Todos",
        "bedrooms": [],
        "baths": "Qualquer",
        "pmin": 400,
        "pmax": 3500,
        "prange": (400, 3500),
        "max_m2": 0,
        "contract": CONTRACT_TYPES[0],
        "extras": [],
        "strict_extras": False,
        "mode": MODE_FALLBACK,
        "pages": 1,
        **{f"portal_{k}": True for k in SCRAPERS},
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _on_community() -> None:
    provs = provinces(st.session_state.community)
    st.session_state.province = provs[0] if provs else ""
    _on_province()


def _on_province() -> None:
    cits = cities(st.session_state.community, st.session_state.province)
    st.session_state.city = cits[0] if cits else ""
    st.session_state.zone = ""


def _on_slider() -> None:
    st.session_state.pmin, st.session_state.pmax = st.session_state.prange


def _on_price_input() -> None:
    lo, hi = sorted((int(st.session_state.pmin), int(st.session_state.pmax)))
    st.session_state.pmin, st.session_state.pmax = lo, hi
    st.session_state.prange = (min(lo, 6000), min(hi, 6000))


def _proxy_status() -> tuple[str, bool]:
    if os.getenv("SCRAPERAPI_KEY"):
        return "ScraperAPI ativo", True
    if os.getenv("ZENROWS_API_KEY"):
        return "ZenRows ativo", True
    if os.getenv("SCRAPER_PROXY_URL"):
        return "Proxy próprio ativo", True
    return "Sem proxy anti-bot", False


def sidebar() -> tuple[SearchParams, list[str], str, bool]:
    ss = st.session_state
    with st.sidebar:
        st.markdown("### Localização")
        st.selectbox("Comunidad Autónoma", communities(), key="community", on_change=_on_community)
        st.selectbox("Provincia", provinces(ss.community), key="province", on_change=_on_province)
        st.selectbox("Municipio", cities(ss.community, ss.province), key="city")
        st.text_input(
            "Bairro / Zona / Código postal (opcional)",
            key="zone",
            placeholder="ex.: " + ", ".join(zones(ss.city)[:3]),
            help="Refina o modo demonstração e é exibido nos resultados. Nos portais, a busca é feita no município.",
        )

        st.markdown("### Imóvel")
        st.selectbox("Tipo de vivienda", PROPERTY_TYPES, key="ptype")
        st.pills("Habitaciones", list(BEDROOM_OPTIONS), selection_mode="multi", key="bedrooms",
                 disabled=ss.ptype in ("Habitación", "Estudio"))
        st.segmented_control("Baños", list(BATH_OPTIONS), key="baths", selection_mode="single")

        st.markdown("### Preço (€/mês)")
        c1, c2 = st.columns(2)
        c1.number_input("Mínimo €", min_value=0, max_value=20000, step=50, key="pmin", on_change=_on_price_input)
        c2.number_input("Máximo €", min_value=0, max_value=20000, step=50, key="pmax", on_change=_on_price_input)
        st.slider("Faixa", 0, 6000, step=50, key="prange", on_change=_on_slider, label_visibility="collapsed",
                  format="%d €")
        st.number_input("Máx. €/m² (0 = sem limite)", min_value=0.0, max_value=100.0, step=0.5, key="max_m2")

        st.markdown("### Modalidad de alquiler")
        st.radio("Contrato", CONTRACT_TYPES, key="contract", label_visibility="collapsed")

        st.markdown("### Extras")
        st.pills("Características", EXTRAS, selection_mode="multi", key="extras", label_visibility="collapsed")
        st.toggle("Exigir extras confirmados no anúncio", key="strict_extras",
                  help="Desligado: extras vão como filtro para o portal (quando suportado). "
                       "Ligado: só mantém anúncios cujo texto menciona todos os extras escolhidos.")

        st.markdown("### Portais")
        cols = st.columns(2)
        for i, (key, cls) in enumerate(SCRAPERS.items()):
            cols[i % 2].checkbox(cls.name, key=f"portal_{key}")

        with st.expander("Avançado"):
            st.radio("Fonte de dados", [MODE_FALLBACK, MODE_REAL, MODE_DEMO], key="mode",
                     help="Sem proxy, IPs de cloud costumam ser bloqueados pelos portais. "
                          "O fallback gera dados de demonstração claramente sinalizados.")
            st.slider("Páginas por portal", 1, 3, key="pages")
            label, active = _proxy_status()
            st.caption(f"Anti-bot: **{label}**" + ("" if active else
                       " — configure `SCRAPERAPI_KEY` ou `ZENROWS_API_KEY` nos *secrets*."))
            if st.button("Limpar cache de buscas", use_container_width=True):
                _cache_store().clear()
                st.toast("Cache limpo.")

        run = st.button("Pesquisar imóveis", type="primary", use_container_width=True,
                        icon=":material/search:")

    rooms = (0,) if ss.ptype == "Estudio" else () if ss.ptype == "Habitación" else tuple(
        sorted(BEDROOM_OPTIONS[b] for b in ss.bedrooms or []))
    lo, hi = sorted((int(ss.pmin), int(ss.pmax)))
    params = SearchParams(
        community=ss.community,
        province=ss.province,
        city=ss.city,
        zone=ss.zone.strip(),
        property_type=ss.ptype,
        bedrooms=rooms,
        min_bathrooms=BATH_OPTIONS.get(ss.baths or "Qualquer", 0),
        price_min=lo,
        price_max=hi,
        max_price_m2=float(ss.max_m2 or 0),
        contract=ss.contract,
        extras=tuple(ss.extras or []),
        strict_extras=bool(ss.strict_extras),
        max_pages=int(ss.pages),
    )
    portals = [k for k in SCRAPERS if ss.get(f"portal_{k}")]
    return params, portals, ss.mode, run


# --------------------------------------------------------------------------- #
# Motor de busca
# --------------------------------------------------------------------------- #
@dataclass
class PortalStatus:
    portal: str
    status: str  # ok | vazio | bloqueado | erro | timeout | não cobre | demo | cache
    count: int = 0
    seconds: float = 0.0
    message: str = ""
    strategy: str = ""


@dataclass
class SearchResult:
    listings: list[Listing] = field(default_factory=list)
    log: list[PortalStatus] = field(default_factory=list)
    used_demo: bool = False
    params: SearchParams | None = None
    finished_at: datetime = field(default_factory=datetime.now)
    elapsed: float = 0.0


@st.cache_resource
def _cache_store() -> dict:
    """Cache em memória compartilhado entre sessões: {(portal, params): (timestamp, listings, strategy)}."""
    return {}


def _scrape_one(key: str, params: SearchParams) -> tuple[list[Listing], float, str]:
    scraper = SCRAPERS[key]()
    t0 = time.perf_counter()
    items = scraper.search(params)
    return items, time.perf_counter() - t0, scraper.last_strategy


def run_search(params: SearchParams, portals: list[str], mode: str) -> SearchResult:
    result = SearchResult(params=params)
    t_start = time.perf_counter()
    progress = st.progress(0.0, text="Preparando consulta…")
    total = max(len(portals), 1)
    done = 0

    def _tick(label: str) -> None:
        nonlocal done
        done += 1
        progress.progress(min(done / total, 1.0), text=f"{label} ({done}/{total})")

    if mode != MODE_DEMO:
        store = _cache_store()
        pending: list[str] = []
        for key in portals:
            scraper = SCRAPERS[key]()
            name = scraper.name
            if not scraper.supports(params):
                result.log.append(PortalStatus(name, "não cobre", message="Cidade/modalidade fora da cobertura do portal"))
                _tick(f"{name}: fora da cobertura")
                continue
            cached = store.get((key, params.cache_key()))
            if cached and time.time() - cached[0] < CACHE_TTL_SECONDS:
                result.listings.extend(cached[1])
                result.log.append(PortalStatus(name, "cache", len(cached[1]), 0.0,
                                               f"Resultado em cache ({int((time.time() - cached[0]) / 60)} min)", cached[2]))
                _tick(f"{name}: cache")
                continue
            pending.append(key)

        if pending:
            pool = ThreadPoolExecutor(max_workers=min(8, len(pending)), thread_name_prefix="scraper")
            futures = {pool.submit(_scrape_one, key, params): key for key in pending}
            try:
                for fut in as_completed(futures, timeout=GLOBAL_TIMEOUT_SECONDS):
                    key = futures[fut]
                    name = SCRAPERS[key].name
                    try:
                        items, secs, strategy = fut.result()
                        result.listings.extend(items)
                        store[(key, params.cache_key())] = (time.time(), items, strategy)
                        result.log.append(PortalStatus(name, "ok" if items else "vazio", len(items), secs,
                                                       "" if items else "Nenhum anúncio reconhecido na página", strategy))
                    except BlockedError as exc:
                        result.log.append(PortalStatus(name, "bloqueado", message=_short(exc)))
                    except Exception as exc:  # noqa: BLE001 - um portal nunca derruba os demais
                        result.log.append(PortalStatus(name, "erro", message=_short(exc)))
                    _tick(f"{name} concluído")
            except FuturesTimeout:
                for fut, key in futures.items():
                    if not fut.done():
                        result.log.append(PortalStatus(SCRAPERS[key].name, "timeout",
                                                       message=f"Sem resposta em {GLOBAL_TIMEOUT_SECONDS}s"))
            finally:
                pool.shutdown(wait=False, cancel_futures=True)

    real_count = sum(1 for li in result.listings if li.source == "real")
    if mode == MODE_DEMO or (mode == MODE_FALLBACK and real_count == 0):
        result.used_demo = True
        demo_items: list[Listing] = []
        for key in portals:
            scraper = SCRAPERS[key]()
            if not scraper.supports(params):
                if mode == MODE_DEMO:
                    result.log.append(PortalStatus(scraper.name, "não cobre", message="Fora da cobertura do portal"))
                continue
            items = demo.generate(params, scraper)
            demo_items.extend(items)
            result.log.append(PortalStatus(scraper.name, "demo", len(items), 0.0, "Dados sintéticos de demonstração"))
            if mode == MODE_DEMO:
                _tick(f"{scraper.name}: demonstração")
        result.listings.extend(demo.inject_cross_portal_duplicates(demo_items) if demo_items else [])

    progress.empty()
    result.elapsed = time.perf_counter() - t_start
    result.finished_at = datetime.now()
    return result


def _short(exc: Exception, limit: int = 220) -> str:
    text = re.sub(r"\s+", " ", str(exc))
    return text if len(text) <= limit else text[:limit] + "…"


# --------------------------------------------------------------------------- #
# Tratamento de dados: filtros locais e deduplicação
# --------------------------------------------------------------------------- #
def apply_filters(items: list[Listing], p: SearchParams) -> list[Listing]:
    """Reaplica os filtros localmente (os portais nem sempre respeitam todos via URL).

    Valores desconhecidos (ex.: banheiros não informados) não eliminam o anúncio.
    """
    out = []
    for li in items:
        if li.price is None:
            continue
        if p.price_min and li.price < p.price_min:
            continue
        if p.price_max and li.price > p.price_max:
            continue
        if p.bedrooms and li.bedrooms is not None:
            ok = li.bedrooms in p.bedrooms or (4 in p.bedrooms and li.bedrooms >= 4)
            if not ok:
                continue
        if p.min_bathrooms and li.bathrooms is not None and li.bathrooms < p.min_bathrooms:
            continue
        if p.max_price_m2 and li.price_m2 is not None and li.price_m2 > p.max_price_m2:
            continue
        if p.property_type != "Todos" and li.source == "demo" and li.property_type != p.property_type:
            continue
        if p.contract != "Todos" and li.contract and li.contract != p.contract:
            continue
        if p.strict_extras and p.extras:
            found = set(li.detected_extras())
            if not set(p.extras) <= found:
                continue
        out.append(li)
    return out


def _dedup_key(li: Listing) -> str:
    if li.size_m2 and li.price:
        area = slugify(li.location.split(",")[0])[:20]
        return f"{int(li.price)}|{int(li.size_m2)}|{li.bedrooms}|{li.bathrooms}|{area}"
    return li.url + "|" + slugify(li.title)[:40]


def deduplicate(items: list[Listing]) -> tuple[pd.DataFrame, int]:
    """Agrupa o mesmo imóvel anunciado em vários portais; mantém o primeiro e lista os demais."""
    groups: dict[str, list[Listing]] = {}
    for li in items:
        groups.setdefault(_dedup_key(li), []).append(li)
    rows = []
    for group in groups.values():
        main = group[0]
        row = main.to_dict()
        others = sorted({g.portal for g in group[1:] if g.portal != main.portal})
        row["also_on"] = ", ".join(others)
        row["n_portals"] = 1 + len(others)
        rows.append(row)
    df = pd.DataFrame(rows)
    removed = len(items) - len(rows)
    if not df.empty:
        for col in ("price", "size_m2", "price_m2"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
        for col in ("bedrooms", "bathrooms"):
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
    return df, removed


# --------------------------------------------------------------------------- #
# Componentes de UI
# --------------------------------------------------------------------------- #
def html_block(markup: str) -> None:
    """Renderiza HTML sem indentação (indentação viraria bloco de código no Markdown)."""
    compact = "".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(compact, unsafe_allow_html=True)


def fmt_eur(v: float | None, decimals: int = 0) -> str:
    if v is None or pd.isna(v):
        return "—"
    s = f"{v:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} €"


def header() -> None:
    label, active = _proxy_status()
    html_block(CSS)
    html_block(
        f"""
        <div class="ar-flag"></div>
        <div class="ar-header">
          <div>
            <h1>AlquilerRadar <span class="ar-accent">España</span></h1>
            <p>Pesquisa consolidada de imóveis para alugar em {len(SCRAPERS)} portais espanhóis.</p>
          </div>
          <div><span class="ar-chip {'on' if active else ''}">{html.escape(label)}</span></div>
        </div>
        """
    )


def kpis(df: pd.DataFrame, removed: int, result: SearchResult) -> None:
    p = result.params
    ref = rent_reference(p.community, p.province, p.city) if p else None
    med_m2 = df["price_m2"].median()
    delta = ""
    if ref and not pd.isna(med_m2):
        diff = (med_m2 / ref - 1) * 100
        cls = "up" if diff > 0 else "down"
        delta = f'<b class="{cls}">{diff:+.0f}%</b> vs. ref. {fmt_eur(ref, 1)}'
    with_results = {x.portal for x in result.log if x.count > 0}
    queried = {x.portal for x in result.log if x.status != "não cobre"}
    cards = [
        ("Imóveis", f"{len(df):,}".replace(",", "."),
         f"{removed} duplicado{'s' if removed != 1 else ''} removido{'s' if removed != 1 else ''}"),
        ("Preço mediano", fmt_eur(df["price"].median()), f"média {fmt_eur(df['price'].mean())}"),
        ("€/m² mediano", fmt_eur(med_m2, 2), delta or "área nem sempre informada"),
        ("Faixa", f"{fmt_eur(df['price'].min()).removesuffix(' €')}–{fmt_eur(df['price'].max())}",
         "mínimo – máximo (€/mês)"),
        ("Portais", f"{len(with_results)}/{len(queried)}", "com resultados / consultados"),
    ]
    html_block(
        '<div class="ar-kpis">' + "".join(
            f'<div class="ar-kpi"><div class="lbl">{lbl}</div><div class="val">{val}</div><div class="sub">{sub}</div></div>'
            for lbl, val, sub in cards
        ) + "</div>"
    )


def table_view(df: pd.DataFrame) -> None:
    cols = ["portal", "title", "price", "size_m2", "price_m2", "bedrooms", "bathrooms", "property_type",
            "contract", "location", "extras_detected", "also_on", "url"]
    st.dataframe(
        df[cols],
        hide_index=True,
        use_container_width=True,
        height=min(640, 38 + 35 * len(df)),
        column_config={
            "portal": st.column_config.TextColumn("Portal", width="small"),
            "title": st.column_config.TextColumn("Título", width="large"),
            "price": st.column_config.NumberColumn("€/mês", format="%.0f €"),
            "size_m2": st.column_config.NumberColumn("m²", format="%.0f"),
            "price_m2": st.column_config.NumberColumn("€/m²", format="%.2f €"),
            "bedrooms": st.column_config.NumberColumn("Hab.", format="%d"),
            "bathrooms": st.column_config.NumberColumn("Baños", format="%d"),
            "property_type": st.column_config.TextColumn("Tipo"),
            "contract": st.column_config.TextColumn("Contrato"),
            "location": st.column_config.TextColumn("Localização"),
            "extras_detected": st.column_config.TextColumn("Extras"),
            "also_on": st.column_config.TextColumn("Também em"),
            "url": st.column_config.LinkColumn("Anúncio", display_text="Abrir ↗", width="small"),
        },
    )


def cards_view(df: pd.DataFrame) -> None:
    pages = max(1, -(-len(df) // CARDS_PER_PAGE))
    page = 1
    if pages > 1:
        page = st.columns([1, 4])[0].number_input(f"Página (de {pages})", 1, pages, 1, key="cards_page")
    chunk = df.iloc[(page - 1) * CARDS_PER_PAGE: page * CARDS_PER_PAGE]
    parts = []
    for _, r in chunk.iterrows():
        esc = html.escape
        img = (f'<div class="img" style="background-image:url(\'{esc(r.image)}\')">' if r.image
               else '<div class="img ph">sem foto')
        meta_bits = [
            "Estudio" if r.bedrooms == 0 else (f"{r.bedrooms} hab." if not pd.isna(r.bedrooms) else None),
            f"{r.bathrooms} baño{'s' if r.bathrooms and r.bathrooms > 1 else ''}" if not pd.isna(r.bathrooms) else None,
            f"{r.size_m2:.0f} m²" if not pd.isna(r.size_m2) else None,
            f"{fmt_eur(r.price_m2, 2)}/m²" if not pd.isna(r.price_m2) else None,
        ]
        tags = [f'<span class="tag">{esc(r.property_type)}</span>' if r.property_type else "",
                f'<span class="tag">{esc(r.contract.split(" /")[0])}</span>' if r.contract else ""]
        tags += [f'<span class="tag gold">{esc(e)}</span>' for e in (r.extras_detected or "").split(", ") if e][:4]
        if r.also_on:
            tags.append(f'<span class="tag">+ {esc(r.also_on)}</span>')
        parts.append(f"""
        <div class="ar-card">
          {img}<span class="portal">{esc(r.portal)}</span></div>
          <div class="body">
            <div class="price">{fmt_eur(r.price)} <small>/mês</small></div>
            <div class="title">{esc(r.title)}</div>
            <div class="meta">{' · '.join(b for b in meta_bits if b)}</div>
            <div class="meta">{esc(r.location)}</div>
            <div class="tags">{''.join(tags)}</div>
            <a class="open" href="{esc(r.url)}" target="_blank" rel="noopener">Ver no {esc(r.portal)} ↗</a>
          </div>
        </div>""")
    html_block(f'<div class="ar-grid">{"".join(parts)}</div>')


def analysis_view(df: pd.DataFrame) -> None:
    portals = sorted(df["portal"].unique())
    color = alt.Color("portal:N", title="Portal",
                      scale=alt.Scale(domain=portals, range=PALETTE[: len(portals)]))
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Preço mediano por portal**")
        agg = df.groupby("portal", as_index=False).agg(mediana=("price", "median"), anuncios=("price", "size"))
        bar = alt.Chart(agg).mark_bar(cornerRadiusEnd=3, height=18).encode(
            x=alt.X("mediana:Q", title="€/mês"),
            y=alt.Y("portal:N", sort="-x", title=None),
            color=alt.value(PALETTE[0]),
            tooltip=[alt.Tooltip("portal:N", title="Portal"), alt.Tooltip("mediana:Q", title="Mediana", format=",.0f"),
                     alt.Tooltip("anuncios:Q", title="Anúncios")],
        ).properties(height=max(160, 34 * len(agg)))
        st.altair_chart(bar, use_container_width=True)
    with c2:
        st.markdown("**Distribuição de preços**")
        hist = alt.Chart(df).mark_bar(color=PALETTE[2], opacity=0.85, cornerRadiusTopLeft=2,
                                      cornerRadiusTopRight=2).encode(
            x=alt.X("price:Q", bin=alt.Bin(maxbins=24), title="€/mês"),
            y=alt.Y("count():Q", title="Anúncios"),
            tooltip=[alt.Tooltip("count():Q", title="Anúncios")],
        ).properties(height=260)
        st.altair_chart(hist, use_container_width=True)

    sized = df.dropna(subset=["size_m2", "price"])
    if len(sized) >= 3:
        st.markdown("**Área × preço**")
        scatter = alt.Chart(sized).mark_circle(size=70, opacity=0.75, stroke="white", strokeWidth=0.5).encode(
            x=alt.X("size_m2:Q", title="m²"),
            y=alt.Y("price:Q", title="€/mês"),
            color=color,
            tooltip=["portal", "title", alt.Tooltip("price:Q", format=",.0f", title="€/mês"),
                     alt.Tooltip("size_m2:Q", title="m²"), alt.Tooltip("price_m2:Q", format=".2f", title="€/m²")],
        ).properties(height=340).interactive()
        st.altair_chart(scatter, use_container_width=True)

    rooms = df.dropna(subset=["bedrooms"])
    if not rooms.empty:
        st.markdown("**Preço mediano por número de quartos**")
        r = rooms.assign(q=rooms["bedrooms"].clip(upper=4).map({0: "Estudio", 1: "1", 2: "2", 3: "3", 4: "4+"}))
        agg = r.groupby("q", as_index=False).agg(mediana=("price", "median"), n=("price", "size"))
        chart = alt.Chart(agg).mark_bar(color=PALETTE[1], cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
            x=alt.X("q:N", sort=["Estudio", "1", "2", "3", "4+"], title="Habitaciones"),
            y=alt.Y("mediana:Q", title="€/mês"),
            tooltip=[alt.Tooltip("q:N", title="Quartos"), alt.Tooltip("mediana:Q", format=",.0f", title="Mediana"),
                     alt.Tooltip("n:Q", title="Anúncios")],
        ).properties(height=240)
        st.altair_chart(chart, use_container_width=True)


def status_view(result: SearchResult) -> None:
    icons = {"ok": "Concluído", "cache": "Cache", "vazio": "Sem resultados", "bloqueado": "Bloqueado (anti-bot)",
             "erro": "Erro", "timeout": "Timeout", "não cobre": "Fora da cobertura", "demo": "Demonstração"}
    log = pd.DataFrame([{
        "Portal": s.portal, "Situação": icons.get(s.status, s.status), "Anúncios": s.count,
        "Tempo (s)": round(s.seconds, 1), "Via": s.strategy or "—", "Detalhe": s.message or "—",
    } for s in result.log])
    st.dataframe(log, hide_index=True, use_container_width=True)
    blocked = [s.portal for s in result.log if s.status in ("bloqueado", "erro", "timeout")]
    if blocked:
        st.caption(
            f"{', '.join(blocked)} não respondeu(ram) como esperado. Em servidores cloud, os portais costumam "
            "bloquear IPs de datacenter; configure `SCRAPERAPI_KEY` ou `ZENROWS_API_KEY` em *Settings → Secrets* "
            "do Streamlit Cloud para contornar."
        )
    st.caption(f"Consulta concluída às {result.finished_at:%H:%M:%S} em {result.elapsed:.1f}s.")


def empty_state(params: SearchParams) -> None:
    ref = rent_reference(params.community, params.province, params.city)
    html_block(
        f"""<div class="ar-empty">
          <h3>Configure os filtros e clique em <em>Pesquisar imóveis</em></h3>
          <p>{html.escape(params.city)} · {html.escape(params.province)} · referência de mercado aproximada
          <b>{fmt_eur(ref, 1)}/m²</b> (≈ {fmt_eur(ref * 75)} por um piso de 75 m²).</p>
        </div>"""
    )


def search_summary(p: SearchParams) -> dict[str, str]:
    return {
        "Data": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "Comunidad": p.community, "Provincia": p.province, "Municipio": p.city, "Zona": p.zone or "—",
        "Tipo": p.property_type,
        "Habitaciones": ", ".join("Estudio" if b == 0 else ("4+" if b == 4 else str(b)) for b in p.bedrooms) or "Todas",
        "Baños mín.": str(p.min_bathrooms or "—"),
        "Preço": f"{p.price_min} – {p.price_max} €", "€/m² máx.": str(p.max_price_m2 or "—"),
        "Contrato": p.contract, "Extras": ", ".join(p.extras) or "—",
    }


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> None:
    _init_state()
    header()
    params, portals, mode, run = sidebar()

    if run:
        if not portals:
            st.warning("Selecione ao menos um portal.")
        else:
            st.session_state.result = run_search(params, portals, mode)
            st.session_state.pop("cards_page", None)

    result: SearchResult | None = st.session_state.get("result")
    if result is None:
        empty_state(params)
        _footer()
        return

    p = result.params
    if p != params:
        st.caption("Os filtros foram alterados desde a última busca. Clique em **Pesquisar imóveis** para atualizar.")

    filtered = apply_filters(result.listings, p)
    df, removed = deduplicate(filtered)

    if result.used_demo:
        st.info(
            "**Modo demonstração.** Os anúncios abaixo são sintéticos, gerados a partir de preços de referência "
            "do mercado, para você explorar o painel. Os links abrem a busca equivalente no portal. "
            + ("" if mode == MODE_DEMO else "Os portais não retornaram dados reais (veja *Status da coleta*)."),
            icon=":material/science:",
        )

    if df.empty:
        html_block('<div class="ar-empty"><h3>Nenhum imóvel encontrado</h3>'
                   '<p>Amplie a faixa de preço, remova extras ou selecione mais portais.</p></div>')
        with st.expander("Status da coleta", expanded=True):
            status_view(result)
        _footer()
        return

    kpis(df, removed, result)

    t1, t2, t3 = st.columns([2, 3, 2])
    sort_by = t1.selectbox("Ordenar por", list(SORT_OPTIONS), label_visibility="collapsed")
    query = t2.text_input("Filtrar resultados", placeholder="Filtrar por texto: bairro, rua, característica…",
                          label_visibility="collapsed")
    col, asc = SORT_OPTIONS[sort_by]
    view = df.sort_values(col, ascending=asc, na_position="last")
    if query.strip():
        q = query.strip().lower()
        mask = view[["title", "location", "description", "features", "extras_detected"]].fillna("").apply(
            lambda r: q in " ".join(r).lower(), axis=1)
        view = view[mask]
    with t3:
        e1, e2 = st.columns(2)
        e1.download_button("CSV", exporter.to_csv(view), exporter.filename(slugify(p.city), "csv"),
                           "text/csv", use_container_width=True, icon=":material/download:")
        e2.download_button("Excel", exporter.to_xlsx(view, search_summary(p)),
                           exporter.filename(slugify(p.city), "xlsx"),
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           use_container_width=True, icon=":material/table_view:")

    tab_list, tab_cards, tab_charts, tab_log = st.tabs(["Lista", "Cards", "Análise", "Status da coleta"])
    with tab_list:
        table_view(view)
        st.caption(f"{len(view)} de {len(df)} imóveis exibidos.")
    with tab_cards:
        cards_view(view)
    with tab_charts:
        analysis_view(view if not view.empty else df)
    with tab_log:
        status_view(result)
    _footer()


def _footer() -> None:
    html_block(
        '<div class="ar-foot">AlquilerRadar España agrega resultados públicos dos portais e redireciona para o anúncio '
        "original. Respeite os termos de uso de cada portal. Preços de referência são estimativas.</div>"
    )


main()
