"""
AlquilerRadar España — assistente de busca de aluguel na Espanha para brasileiros.

O servidor do painel não acessa os portais: ele monta a busca e abre os portais oficiais; os
anúncios chegam pelo botão de captura, que roda no navegador da própria pessoa. Estima o custo de
entrada e traz um checklist contra golpes.

Execução local:  streamlit run app.py
"""

from __future__ import annotations

import html
import re
import time

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from core import access, capture, checklist, costs, references, shortlist
from core.filters import (
    BATH_OPTIONS,
    BEDROOM_OPTIONS,
    CONTRACT_LONG,
    CONTRACT_TYPES,
    EXTRA_PT,
    EXTRAS,
    PROPERTY_TYPES,
    SearchFilters,
)
from core.locations import DEFAULT_CITY, DEFAULT_COMMUNITY, DEFAULT_PROVINCE, cities, communities, provinces
from core.portals import PORTALS, available_portals, build_link

st.set_page_config(
    page_title="AlquilerRadar España",
    page_icon=":material/travel_explore:",
    layout="wide",
    initial_sidebar_state="expanded",
)

MAX_ATTEMPTS = 5
LOCK_SECONDS = 10 * 60

# Busca fixa exibida a quem não tem código válido
DEMO_FILTERS = SearchFilters(
    community="Comunitat Valenciana",
    province="Valencia",
    city="Valencia",
    property_type="Piso / Apartamento",
    bedrooms=(2,),
    min_bathrooms=1,
    price_min=800,
    price_max=1200,
    contract=CONTRACT_LONG,
    extras=("Amueblado",),
)
DEMO_RENT = 1000.0

CSS = """
<style>
:root {
  --ar-red: #AA151B; --ar-gold: #D4AF37; --ar-gold-soft: #F1BF00;
  --ar-card: #FFFFFF; --ar-border: #E2E8F0; --ar-text: #1E293B; --ar-muted: #64748B;
}
.block-container { padding-top: 1.2rem; padding-bottom: 3rem; max-width: 1200px; }
.ar-flag { height: 5px; border-radius: 3px; margin-bottom: 1.1rem;
  background: linear-gradient(to bottom, var(--ar-red) 0 25%, var(--ar-gold-soft) 25% 75%, var(--ar-red) 75% 100%); }
.ar-header { display:flex; align-items:flex-end; justify-content:space-between; gap:1rem; flex-wrap:wrap;
  border-bottom: 1px solid var(--ar-border); padding-bottom: .9rem; margin-bottom: 1.2rem; }
.ar-header h1 { font-size: 1.85rem; font-weight: 700; color: var(--ar-text) !important; margin: 0; padding: 0; letter-spacing: -.02em; }
.ar-header .ar-accent { color: var(--ar-red); font-weight: 600; }
.ar-header p { color: var(--ar-muted); margin: .25rem 0 0 0; font-size: .95rem; max-width: 720px; }
.ar-chip { display:inline-block; padding: .18rem .6rem; border-radius: 999px; font-size: .75rem; font-weight: 600;
  border: 1px solid var(--ar-border); background: var(--ar-card); color: var(--ar-muted); }
.ar-chip.on { border-color: rgba(212,175,55,.6); color: #7C6A2E; background: #FFFBEB; }
.ar-chip.demo { border-color: rgba(170,21,27,.35); color: var(--ar-red); background: #FEF2F2; }
.ar-kpis { display:grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: .8rem; margin: .4rem 0 1rem; }
.ar-kpi { background: var(--ar-card); border: 1px solid var(--ar-border); border-top: 2px solid var(--ar-gold);
  border-radius: 10px; padding: .85rem 1rem; }
.ar-kpi .lbl { font-size: .74rem; text-transform: uppercase; letter-spacing: .06em; color: var(--ar-muted); font-weight: 600; }
.ar-kpi .val { font-size: 1.45rem; font-weight: 700; color: var(--ar-text); margin-top: .15rem; font-variant-numeric: tabular-nums; }
.ar-kpi .sub { font-size: .78rem; color: var(--ar-muted); margin-top: .1rem; }
.ar-est { display:inline-block; font-size:.7rem; font-weight:700; letter-spacing:.05em; text-transform:uppercase;
  color:#7C6A2E; background:#FFFBEB; border:1px solid rgba(212,175,55,.5); border-radius:5px; padding:.1rem .45rem; }
.ar-portal-scope { color: var(--ar-muted); font-size: .82rem; margin-top: -.4rem; }
section[data-testid="stSidebar"] { border-right: 1px solid var(--ar-border); }
section[data-testid="stSidebar"] h3 { font-size: .78rem !important; text-transform: uppercase; letter-spacing: .07em;
  color: var(--ar-muted) !important; margin: 1rem 0 .2rem !important; padding: 0 !important; }
.stTabs [data-baseweb="tab-list"] { gap: 1.2rem; border-bottom: 1px solid var(--ar-border); }
.stTabs [aria-selected="true"] { color: var(--ar-red) !important; }
.ar-foot { color: var(--ar-muted); font-size: .76rem; margin-top: 2rem; border-top: 1px solid var(--ar-border); padding-top: .8rem; }
</style>
"""


# --------------------------------------------------------------------------- #
# Utilidades
# --------------------------------------------------------------------------- #
def html_block(markup: str) -> None:
    """Renderiza HTML sem indentação (indentação viraria bloco de código no Markdown)."""
    st.markdown(" ".join(line.strip() for line in markup.splitlines() if line.strip()), unsafe_allow_html=True)


def money(v: float, symbol: str = "€", decimals: int = 0) -> str:
    s = f"{v:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}" if symbol == "R$" else f"{s} €"


def date_br(d) -> str:
    return d.strftime("%d/%m/%Y")


# --------------------------------------------------------------------------- #
# Acesso
# --------------------------------------------------------------------------- #
def _code_entries() -> list[access.CodeEntry]:
    try:
        raw = st.secrets.get("access_codes")
    except Exception:  # noqa: BLE001 - sem secrets.toml
        raw = None
    return access.parse_codes(raw)


def current_access() -> access.AccessResult:
    """Revalida a cada execução: código removido dos secrets ou vencido perde o acesso na hora."""
    code = st.session_state.get("access_code", "")
    if not code:
        return access.AccessResult(False, "vazio")
    result = access.check_code(code, _code_entries())
    if not result.ok:
        st.session_state.pop("access_code", None)
        st.session_state.access_msg = "Seu código expirou." if result.reason == "expirado" else ""
    return result


def _try_login(typed: str) -> None:
    ss = st.session_state
    if time.time() < ss.get("locked_until", 0):
        return
    result = access.check_code(typed, _code_entries())
    if result.ok:
        ss.access_code = access.normalize(typed)
        ss.attempts = 0
        ss.access_msg = ""
        for key in [k for k in ss if str(k).startswith("calc_")]:  # sai dos valores da demonstração
            del ss[key]
        return
    ss.attempts = ss.get("attempts", 0) + 1
    if ss.attempts >= MAX_ATTEMPTS:
        ss.locked_until = time.time() + LOCK_SECONDS
        ss.attempts = 0
    ss.access_msg = {
        "vazio": "Digite o código.",
        "invalido": "Código não reconhecido.",
        "expirado": f"Este código venceu em {date_br(result.expires)}." if result.expires else "Código vencido.",
        "sem-config": "O acesso não está disponível no momento.",
    }.get(result.reason, "Código não reconhecido.")


def _logout() -> None:
    for key in ("access_code", "access_msg"):
        st.session_state.pop(key, None)


def access_box(acc: access.AccessResult) -> None:
    ss = st.session_state
    st.markdown("### Acesso")
    if acc.ok:
        who = f" ({acc.label})" if acc.label else ""
        st.success(f"Acesso liberado{who} até {date_br(acc.expires)}.", icon=":material/verified_user:")
        st.button("Sair", on_click=_logout, use_container_width=True)
        return
    locked = time.time() < ss.get("locked_until", 0)
    with st.form("login", border=False, clear_on_submit=True):
        typed = st.text_input("Código de acesso", type="password", disabled=locked,
                              placeholder="Seu código individual")
        submitted = st.form_submit_button("Entrar", type="primary", use_container_width=True, disabled=locked)
    if submitted:
        _try_login(typed)
        st.rerun()
    if locked:
        mins = int((ss.locked_until - time.time()) // 60) + 1
        st.error(f"Muitas tentativas. Tente de novo em {mins} min.")
    elif ss.get("access_msg"):
        st.error(ss.access_msg)
    st.caption("Sem código, o painel mostra uma demonstração com uma busca de exemplo.")


# --------------------------------------------------------------------------- #
# Filtros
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
        "pmin": 600,
        "pmax": 1500,
        "prange": (600, 1500),
        "max_m2": 0.0,
        "contract": CONTRACT_TYPES[0],
        "extras": [],
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _on_community() -> None:
    provs = provinces(st.session_state.community)
    st.session_state.province = provs[0] if provs else ""
    _on_province()


def _on_province() -> None:
    cits = cities(st.session_state.community, st.session_state.province)
    # Preferir a capital (município com o mesmo nome da província), ex.: Madrid, Valencia, Alicante
    capital = next((c for c in cits if c.split(" /")[0] == st.session_state.province), None)
    st.session_state.city = capital or (cits[0] if cits else "")


def _on_slider() -> None:
    st.session_state.pmin, st.session_state.pmax = st.session_state.prange


def _on_price_input() -> None:
    lo, hi = sorted((int(st.session_state.pmin), int(st.session_state.pmax)))
    st.session_state.pmin, st.session_state.pmax = lo, hi
    st.session_state.prange = (min(lo, 6000), min(hi, 6000))


def filters_sidebar() -> SearchFilters:
    ss = st.session_state
    st.markdown("### Localização")
    st.selectbox("Comunidad Autónoma", communities(), key="community", on_change=_on_community)
    st.selectbox("Provincia", provinces(ss.community), key="province", on_change=_on_province)
    st.selectbox("Municipio", cities(ss.community, ss.province), key="city")
    st.text_input("Bairro / zona / CEP (opcional)", key="zone", placeholder="ex.: Ruzafa ou 46004")

    st.markdown("### Imóvel")
    st.selectbox("Tipo de vivienda", PROPERTY_TYPES, key="ptype")
    st.pills("Habitaciones (quartos)", list(BEDROOM_OPTIONS), selection_mode="multi", key="bedrooms",
             disabled=ss.ptype in ("Habitación", "Estudio"))
    st.segmented_control("Baños (banheiros)", list(BATH_OPTIONS), key="baths", selection_mode="single")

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
    st.pills("Características", EXTRAS, selection_mode="multi", key="extras", label_visibility="collapsed",
             format_func=lambda e: f"{e} · {EXTRA_PT[e]}")

    bedrooms = (0,) if ss.ptype == "Estudio" else () if ss.ptype == "Habitación" else tuple(
        sorted(BEDROOM_OPTIONS[b] for b in ss.bedrooms or []))
    lo, hi = sorted((int(ss.pmin), int(ss.pmax)))
    return SearchFilters(
        community=ss.community,
        province=ss.province,
        city=ss.city,
        zone=ss.zone.strip(),
        property_type=ss.ptype,
        bedrooms=bedrooms,
        min_bathrooms=BATH_OPTIONS.get(ss.baths or "Qualquer", 0),
        price_min=lo,
        price_max=hi,
        max_price_m2=float(ss.max_m2 or 0),
        contract=ss.contract,
        extras=tuple(ss.extras or []),
    )


# --------------------------------------------------------------------------- #
# Seções
# --------------------------------------------------------------------------- #
def header(acc: access.AccessResult) -> None:
    chip = (f'<span class="ar-chip on">Acesso até {date_br(acc.expires)}</span>' if acc.ok
            else '<span class="ar-chip demo">Demonstração</span>')
    html_block(CSS)
    html_block(f"""
        <div class="ar-flag"></div>
        <div class="ar-header">
          <div>
            <h1>AlquilerRadar <span class="ar-accent">España</span></h1>
            <p>Assistente de busca de aluguel na Espanha para brasileiros: abra os portais oficiais a partir dos
            seus filtros, capture os anúncios numa lista única do menor para o maior preço, estime quanto vai pagar
            na entrada e confira o checklist contra golpes.</p>
          </div>
          <div>{chip}</div>
        </div>""")


def reference_box(f: SearchFilters) -> None:
    ref = references.for_city(f.city)
    if ref is None:
        return  # sem fonte confiável, nada é exibido
    html_block(f"""
        <div class="ar-kpis"><div class="ar-kpi">
          <div class="lbl">Preço de referência · {html.escape(ref.city)}</div>
          <div class="val">{money(ref.value_m2, decimals=2)}/m²</div>
          <div class="sub">Fonte: <a href="{html.escape(ref.url)}" target="_blank" rel="noopener">
          {html.escape(ref.source)}</a> · dado de {html.escape(ref.date)}</div>
        </div></div>""")


def portals_section(f: SearchFilters) -> None:
    portals = available_portals(f)
    hidden = [p for p in PORTALS if p not in portals]
    links = [build_link(p, f) for p in portals]

    st.markdown(f"#### Portais para {html.escape(f.city)}")
    st.caption(f"{len(portals)} portal(is) atendem esta cidade e modalidade. Cada botão abre o site oficial "
               "em uma nova aba.")
    if not all(link.prefilled for link in links):
        st.info("Botão **Abrir busca filtrada**: o link já leva parte dos filtros. **Abrir página inicial**: o formato "
                "de busca desse portal ainda está sendo confirmado. Em ambos, aplique à mão os filtros da lista.",
                icon=":material/info:")

    cols = st.columns(2)
    for i, link in enumerate(links):
        with cols[i % 2].container(border=True):
            st.markdown(f"**{link.portal.name}**")
            html_block(f'<div class="ar-portal-scope">{html.escape(link.portal.scope)}</div>')
            label = "Abrir busca filtrada" if link.prefilled else "Abrir página inicial"
            st.link_button(f"{label} — {link.portal.name}", link.url, type="primary" if link.prefilled else "secondary",
                           use_container_width=True, icon=":material/open_in_new:")
            if link.note:
                st.caption(link.note)
            if link.manual:
                st.warning("**Aplique à mão neste portal:**\n" + "\n".join(f"- {m}" for m in link.manual),
                           icon=":material/tune:")
            else:
                st.caption("Todos os filtros já vão no link.")
    if hidden:
        st.caption("Não aparecem aqui: " + ", ".join(p.name for p in hidden)
                   + " — atuam só em média temporada (contrato por meses) e em algumas cidades grandes.")
    st.info("**Dica:** depois de abrir a busca, veja se o portal permite salvá-la e ativar alertas por e-mail. "
            "Assim os anúncios novos chegam até você. Achou um que interessa? Cole o link na aba "
            "**Minha lista de imóveis** para comparar.", icon=":material/notifications:")


# --------------------------------------------------------------------------- #
# Minha lista de imóveis
# --------------------------------------------------------------------------- #
def _items() -> list[shortlist.Item]:
    return st.session_state.setdefault("shortlist", [])


def _toggle_check(item_id: str, check: str) -> None:
    for item in _items():
        if item.id == item_id:
            on = st.session_state[f"it_{item_id}_{check}"]
            item.checks = [c for c in item.checks if c != check] + ([check] if on else [])


def _remove_item(item_id: str) -> None:
    st.session_state.shortlist = [i for i in _items() if i.id != item_id]


def _md_escape(text: str) -> str:
    """Texto vindo de páginas de terceiros: exibido literalmente, sem interpretar markdown/HTML."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>~$])", r"\\\1", text)


BOOKMARKLET_HTML = """
<div style="font-family:'Source Sans Pro',sans-serif;display:flex;align-items:center;gap:14px;flex-wrap:wrap">
  <a href="{href}" onclick="alert('Não clique aqui: arraste este botão até a barra de favoritos do navegador.');return false;"
     style="background:#AA151B;color:#fff;padding:9px 16px;border-radius:8px;text-decoration:none;
            font-weight:600;cursor:grab;border:2px dashed #D4AF37">Capturar anúncios</a>
  <span style="color:#475569;font-size:14px">&larr; arraste este botão para a barra de favoritos</span>
</div>"""


def _capture_section(f: SearchFilters) -> None:
    st.markdown("**Captura automática dos anúncios**")
    with st.expander("Como funciona e como instalar o botão (uma vez só)", expanded=not _items()):
        st.markdown(
            "1. Mostre a barra de favoritos do navegador (**Ctrl+Shift+B** no Chrome/Edge, "
            "**Cmd+Shift+B** no Mac).\n"
            "2. Arraste o botão vermelho abaixo até essa barra.\n"
            "3. Na aba **Buscar nos portais**, abra um portal, faça a busca e espere a lista de resultados.\n"
            "4. Clique no favorito **Capturar anúncios**. Os anúncios da página são copiados.\n"
            "5. Volte aqui e cole no campo **Colar captura**.")
        components.html(BOOKMARKLET_HTML.format(href=html.escape(capture.bookmarklet_url(), quote=True)),
                        height=56)
        st.caption("O botão lê só a página que você está vendo no seu navegador e copia os anúncios para "
                   "a área de transferência. Ele não envia nada a nenhum servidor, e o painel não acessa os "
                   "portais. Captura a página atual: para mais anúncios, vá para a página 2 do portal e "
                   "capture de novo. Funciona no computador; no celular, favoritos assim são pouco práticos.")
        with st.popover("Não consegue arrastar?"):
            st.markdown("Crie um favorito qualquer, edite-o e cole este código no campo **URL/endereço**:")
            st.code(capture.bookmarklet_url(), language=None, wrap_lines=True)

    with st.form("paste_capture", clear_on_submit=True):
        text = st.text_area("Colar captura", height=80,
                            placeholder="Depois de clicar em \"Capturar anúncios\" no portal, cole aqui (Ctrl+V)")
        only_match = st.checkbox("Ignorar anúncios fora da minha faixa de preço e quartos", value=True,
                                 help="Usa a faixa de preço e os quartos escolhidos na barra lateral.")
        go = st.form_submit_button("Importar anúncios", type="primary", icon=":material/download_done:")
    if not go:
        return
    contract = f.contract if f.contract in shortlist.CONTRACT_OPTIONS else shortlist.CONTRACT_OPTIONS[0]
    res = capture.parse(text, contract)
    for e in res.errors:
        st.error(e)
    if not res.items:
        return
    known = {i.url for i in _items()}
    outside = [i for i in res.items if only_match and capture.outside_filters(i, f.price_min, f.price_max, f.bedrooms)]
    fresh = [i for i in res.items if i not in outside and i.url not in known]
    _items().extend(fresh)
    notes = []
    if outside:
        notes.append(f"{len(outside)} fora da sua faixa de preço ou quartos")
    if len(res.items) - len(outside) - len(fresh):
        notes.append(f"{len(res.items) - len(outside) - len(fresh)} já estavam na lista")
    if res.skipped_foreign or res.skipped_invalid:
        notes.append(f"{res.skipped_foreign + res.skipped_invalid} link(s) sem preço ou de outro site")
    st.success(f"{len(fresh)} anúncio(s) do {res.portal} adicionado(s) à lista."
               + (" Ignorados: " + "; ".join(notes) + "." if notes else ""))
    missing = sum(1 for i in fresh if i.size_m2 is None or i.bedrooms is None)
    if missing:
        st.caption(f"Em {missing} anúncio(s) não deu para ler a área ou os quartos na página. "
                   "Confira no anúncio antes de decidir.")


def _add_form(f: SearchFilters) -> None:
    default_contract = f.contract if f.contract in shortlist.CONTRACT_OPTIONS else shortlist.CONTRACT_OPTIONS[0]
    with st.expander("Adicionar um anúncio à mão"), st.form("add_item", clear_on_submit=True):
        url = st.text_input("Link do anúncio", placeholder="Cole aqui o link da página do anúncio no portal")
        c1, c2, c3, c4 = st.columns(4)
        price = c1.number_input("Preço (€/mês)", min_value=0.0, value=None, step=50.0, format="%.0f")
        size = c2.number_input("Área (m²)", min_value=0.0, value=None, step=5.0, format="%.0f")
        rooms = c3.number_input("Quartos", min_value=0, value=None, step=1, help="0 = estúdio")
        baths = c4.number_input("Banheiros", min_value=0, value=None, step=1)
        c5, c6 = st.columns(2)
        area = c5.text_input("Bairro / zona", placeholder="ex.: Ruzafa")
        contract = c6.selectbox("Modalidade", shortlist.CONTRACT_OPTIONS,
                                index=shortlist.CONTRACT_OPTIONS.index(default_contract))
        notes = st.text_input("Observações (opcional)", placeholder="ex.: mobiliado, 3º andar sem elevador")
        submitted = st.form_submit_button("Adicionar à lista", type="primary", icon=":material/add:")
    if not submitted:
        return
    errors, warnings = shortlist.validate(url, price or 0, _items())
    for e in errors:
        st.error(e)
    if errors:
        return
    _items().append(shortlist.Item(url=url.strip(), price=float(price), size_m2=size, bedrooms=rooms,
                                   bathrooms=baths, area=area.strip(), contract=contract, notes=notes.strip()))
    st.success("Anúncio adicionado.")
    for w in warnings:
        st.warning(w, icon=":material/gpp_maybe:")


def _item_card(rank: int, item: shortlist.Item) -> None:
    total, refundable = item.entry_cost()
    details = [
        ("estúdio" if item.bedrooms == 0 else f"{item.bedrooms} quarto(s)") if item.bedrooms is not None else None,
        f"{item.bathrooms} banheiro(s)" if item.bathrooms is not None else None,
        f"{item.size_m2:.0f} m²" if item.size_m2 else None,
        f"{money(item.price_m2, decimals=2)}/m²" if item.price_m2 else None,
        item.area or None,
    ]
    with st.container(border=True):
        left, right = st.columns([3, 2])
        with left:
            st.markdown(f"**{rank}º · {money(item.price)}/mês** · {html.escape(item.portal)}")
            if item.title:
                st.markdown(_md_escape(item.title))
            st.caption(" · ".join(d for d in details if d) or "Sem detalhes informados")
            st.caption(f"{item.contract}" + (f" · {item.notes}" if item.notes else ""))
        with right:
            st.link_button(f"Abrir anúncio no {item.portal}", item.url, type="primary",
                           use_container_width=True, icon=":material/open_in_new:")
            st.caption(f"Entrada estimada: **{money(total)}** (devolvível: {money(refundable)})")
        # Estado ligado ao id do anúncio (não à posição), para não "pular" de card quando a lista reordena
        done = len(item.checks)
        t1, t2 = st.columns([3, 1])
        show = t1.toggle(f"Checklist deste anúncio ({done}/{len(shortlist.ITEM_CHECKS)})", key=f"show_{item.id}")
        t2.button("Remover", key=f"rm_{item.id}", on_click=_remove_item, args=(item.id,),
                  icon=":material/delete:", use_container_width=True)
        if show:
            for check, label in shortlist.ITEM_CHECKS:
                key = f"it_{item.id}_{check}"
                st.session_state.setdefault(key, check in item.checks)
                st.checkbox(label, key=key, on_change=_toggle_check, args=(item.id, check))


def _save_load() -> None:
    with st.expander("Guardar ou recuperar a lista"):
        st.caption("A lista fica só nesta sessão do navegador e some ao fechar a página. Baixe o arquivo "
                   "para guardar e carregue-o depois para continuar.")
        with st.form("import_list", border=False, clear_on_submit=True):
            up = st.file_uploader("Carregar lista salva (CSV)", type=["csv"])
            load = st.form_submit_button("Carregar", icon=":material/upload:")
        if load and up is not None:
            new, skipped = shortlist.from_csv(up.getvalue())
            known = {i.url for i in _items()}
            added = [i for i in new if i.url not in known]
            _items().extend(added)
            st.success(f"{len(added)} anúncio(s) carregado(s)"
                       + (f"; {skipped} linha(s) ignorada(s)." if skipped else "."))
        items = _items()
        st.download_button("Baixar minha lista (CSV)", shortlist.to_csv(items), "minha_lista_imoveis.csv",
                           "text/csv", disabled=not items, icon=":material/download:")


def shortlist_section(f: SearchFilters, demo: bool) -> None:
    st.markdown("#### Minha lista de imóveis")
    st.caption("Traga para cá os anúncios dos portais com o botão de captura (ou um a um, à mão). O painel "
               "ordena do menor para o maior preço, calcula €/m² e o custo de entrada estimado e acompanha um "
               "checklist por anúncio. O painel não confere anúncios: os dados são os que aparecem no portal.")
    if demo:
        st.info("Disponível com código de acesso.", icon=":material/lock:")
        return
    _capture_section(f)
    _add_form(f)
    _save_load()

    items = shortlist.sorted_by_price(_items())
    if not items:
        st.caption("Sua lista está vazia.")
    else:
        prices = [i.price for i in items]
        html_block(f"""
            <div class="ar-kpis">
              <div class="ar-kpi"><div class="lbl">Imóveis na lista</div><div class="val">{len(items)}</div>
                <div class="sub">ordenados do menor para o maior preço</div></div>
              <div class="ar-kpi"><div class="lbl">Menor preço</div><div class="val">{money(min(prices))}</div>
                <div class="sub">por mês</div></div>
              <div class="ar-kpi"><div class="lbl">Maior preço</div><div class="val">{money(max(prices))}</div>
                <div class="sub">por mês</div></div>
            </div>""")
        for rank, item in enumerate(items, start=1):
            _item_card(rank, item)



def _calc_defaults(f: SearchFilters, rent: float) -> None:
    d = costs.default_inputs(f.contract, rent)
    for field_name, value in d.__dict__.items():
        st.session_state[f"calc_{field_name}"] = float(value)
    st.session_state.calc_contract = f.contract


def cost_section(f: SearchFilters, demo: bool) -> None:
    ss = st.session_state
    html_block('<span class="ar-est">Estimativa</span>')
    st.markdown("#### Custo de entrada")
    st.caption("Quanto você precisa ter disponível para assinar o contrato. Todos os valores são editáveis "
               "e servem de estimativa: confirme cada um no contrato.")

    suggested = float(round(((f.price_min + f.price_max) / 2 if f.price_max else 1000) / 50) * 50)
    if demo:
        _calc_defaults(f, DEMO_RENT)
    elif "calc_rent" not in ss or ss.get("calc_contract") != f.contract:
        _calc_defaults(f, ss.get("calc_rent", suggested) if "calc_rent" in ss else suggested)

    c1, c2, c3 = st.columns(3)
    c1.number_input("Aluguel mensal (€)", 0.0, 20000.0, step=50.0, key="calc_rent", disabled=demo, format="%.0f")
    c2.number_input("Meses de aluguel adiantado", 0.0, 12.0, step=1.0, key="calc_months_upfront", disabled=demo, format="%.0f")
    c3.number_input("Fiança legal — fianza (meses)", 0.0, 12.0, step=1.0, key="calc_deposit_months", disabled=demo, format="%.0f",
                    help="Regra geral: 1 mês na moradia habitual e 2 meses em contrato de temporada (LAU art. 36.1).")
    c1.number_input("Garantia adicional (meses)", 0.0, 12.0, step=1.0, key="calc_extra_guarantee_months",
                    disabled=demo, format="%.0f", help="Na moradia habitual, no máximo 2 meses (LAU art. 36.5).")
    c2.number_input("Honorários de imobiliária (€)", 0.0, 50000.0, step=50.0, key="calc_agency_fee", disabled=demo, format="%.0f",
                    help="Na moradia habitual, pagos pelo proprietário (Ley 12/2023). Em temporada, pergunte.")
    c3.number_input("Seguro de impagamento / aval (€)", 0.0, 50000.0, step=50.0, key="calc_guarantee_insurance",
                    disabled=demo, format="%.0f")
    c1.number_input("Ligação de contas (€)", 0.0, 10000.0, step=25.0, key="calc_utilities_setup", disabled=demo, format="%.0f")
    c2.number_input("Mudança e móveis (€)", 0.0, 50000.0, step=50.0, key="calc_moving", disabled=demo, format="%.0f")
    c3.number_input("Outros (€)", 0.0, 50000.0, step=50.0, key="calc_other", disabled=demo, format="%.0f")
    if not demo:
        st.button("Restaurar valores padrão", on_click=_calc_defaults, args=(f, suggested))

    inp = costs.CostInputs(**{k: float(ss[f"calc_{k}"]) for k in costs.CostInputs().__dict__})
    lines = costs.compute(inp)
    total, refundable, sunk = costs.totals(lines)

    rate = st.number_input("Cotação do euro em reais (opcional — informe a do dia)", 0.0, 100.0, step=0.01,
                           key="eur_brl", disabled=demo, format="%.2f")
    brl = (f"≈ {money(total * rate, 'R$')} (cotação {money(rate, 'R$', 2)})" if rate
           else "informe a cotação para ver em R$")
    html_block(f"""
        <div class="ar-kpis">
          <div class="ar-kpi"><div class="lbl">Total estimado na entrada</div>
            <div class="val">{money(total)}</div><div class="sub">{brl}</div></div>
          <div class="ar-kpi"><div class="lbl">Devolvível ao sair</div>
            <div class="val">{money(refundable)}</div><div class="sub">fiança e garantia, se não houver danos ou dívidas</div></div>
          <div class="ar-kpi"><div class="lbl">Não volta</div>
            <div class="val">{money(sunk)}</div><div class="sub">aluguel adiantado, taxas e despesas</div></div>
        </div>""")
    if lines:
        st.dataframe(
            pd.DataFrame([{"Item": x.label, "Valor (€)": x.amount, "Devolvível": "Sim" if x.refundable else "Não"}
                          for x in lines]),
            hide_index=True, use_container_width=True,
            column_config={"Valor (€)": st.column_config.NumberColumn(format="%.0f €")},
        )
    for w in costs.warnings(inp, f.contract):
        st.warning(w, icon=":material/report:")


def checklist_section(demo: bool) -> None:
    st.markdown("#### Checklist contra golpes")
    st.caption("Marque cada item antes de pagar qualquer valor. As marcações ficam só nesta sessão do navegador.")
    sections = checklist.CHECKLIST[:1] if demo else checklist.CHECKLIST
    ids = [item_id for _, items in sections for item_id, _, _ in items]
    done = sum(1 for i in ids if st.session_state.get(f"chk_{i}"))
    st.progress(done / len(ids), text=f"{done} de {len(ids)} itens conferidos")
    for title, items in sections:
        st.markdown(f"**{title}**")
        for item_id, text, why in items:
            st.checkbox(text, key=f"chk_{item_id}", help=why)
    if demo:
        st.info(f"Na demonstração aparece só a primeira parte. Com código de acesso você vê os "
                f"{len(checklist.all_ids())} itens completos.", icon=":material/lock:")


def footer() -> None:
    html_block(
        '<div class="ar-foot">O AlquilerRadar España não acessa os portais nem verifica anúncios: os botões abrem '
        "as buscas nos sites oficiais, e a captura lê só a página que você abriu no seu navegador. A sua lista "
        "fica nesta sessão (baixe o CSV para guardar). Confira sempre o anúncio original antes de decidir. "
        "Os valores da calculadora são estimativas editáveis e não substituem a leitura do contrato nem "
        "orientação jurídica. Preços de referência só aparecem quando há fonte, link e data.</div>"
    )


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> None:
    _init_state()
    acc = current_access()
    demo = not acc.ok
    header(acc)

    with st.sidebar:
        access_box(acc)
        if demo:
            st.markdown("### Busca de exemplo")
            st.caption("Valencia · piso de 2 quartos · 1+ banheiro · 800 a 1.200 €/mês · moradia habitual · "
                       "mobiliado. Entre com seu código para escolher seus filtros.")
            f = DEMO_FILTERS
        else:
            f = filters_sidebar()

    if demo:
        st.info("**Demonstração.** Você está vendo uma busca de exemplo fixa. Para montar a sua busca, "
                "editar a calculadora e ver o checklist completo, entre com seu código de acesso na barra lateral.",
                icon=":material/visibility:")

    tab_portals, tab_list, tab_costs, tab_check = st.tabs(
        ["Buscar nos portais", "Minha lista de imóveis", "Custo de entrada", "Checklist antigolpe"])
    with tab_portals:
        reference_box(f)
        portals_section(f)
    with tab_list:
        shortlist_section(f, demo)
    with tab_costs:
        cost_section(f, demo)
    with tab_check:
        checklist_section(demo)
    footer()


main()
