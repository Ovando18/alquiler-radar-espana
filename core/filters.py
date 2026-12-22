"""Filtros de busca escolhidos na barra lateral e sua descrição em português."""

from __future__ import annotations

from dataclasses import dataclass

PROPERTY_TYPES = [
    "Todos",
    "Piso / Apartamento",
    "Ático",
    "Dúplex",
    "Estudio",
    "Casa / Chalet",
    "Habitación",
]

CONTRACT_ANY = "Todos"
CONTRACT_LONG = "Larga temporada / Residencial"
CONTRACT_TEMP = "Alquiler temporal / Por meses"
CONTRACT_VAC = "Vacacional"
CONTRACT_TYPES = [CONTRACT_ANY, CONTRACT_LONG, CONTRACT_TEMP, CONTRACT_VAC]

EXTRAS = [
    "Amueblado",
    "Ascensor",
    "Aire acondicionado",
    "Terraza / Balcón",
    "Garaje / Parking",
    "Piscina",
    "Admite mascotas",
]
# Tradução exibida ao lado do termo espanhol, para quem ainda não conhece o vocabulário
EXTRA_PT = {
    "Amueblado": "mobiliado",
    "Ascensor": "elevador",
    "Aire acondicionado": "ar-condicionado",
    "Terraza / Balcón": "terraço / varanda",
    "Garaje / Parking": "garagem",
    "Piscina": "piscina",
    "Admite mascotas": "aceita pets",
}

BEDROOM_OPTIONS = {"Estudio (0)": 0, "1 hab.": 1, "2 hab.": 2, "3 hab.": 3, "4+ hab.": 4}
BATH_OPTIONS = {"Qualquer": 0, "1+": 1, "2+": 2, "3+": 3}


@dataclass(frozen=True)
class SearchFilters:
    community: str
    province: str
    city: str
    zone: str = ""
    property_type: str = "Todos"
    bedrooms: tuple[int, ...] = ()  # 0 = estudio, 4 = 4 ou mais
    min_bathrooms: int = 0
    price_min: int = 0
    price_max: int = 0
    max_price_m2: float = 0.0
    contract: str = CONTRACT_ANY
    extras: tuple[str, ...] = ()


def _rooms_text(bedrooms: tuple[int, ...]) -> str:
    names = ["estúdio" if b == 0 else ("4 ou mais" if b == 4 else str(b)) for b in sorted(bedrooms)]
    return ", ".join(names)


def describe(f: SearchFilters) -> dict[str, str]:
    """Filtros ativos -> texto da instrução para aplicar à mão no portal.

    As chaves são as mesmas que os montadores de URL marcam como "aplicado".
    A localização está sempre presente.
    """
    out: dict[str, str] = {"cidade": f"Cidade: {f.city} ({f.province})"}
    if f.zone:
        out["zona"] = f"Bairro / zona / CEP: {f.zone}"
    if f.property_type != "Todos":
        out["tipo"] = f"Tipo de imóvel: {f.property_type}"
    if f.bedrooms:
        out["quartos"] = f"Quartos (habitaciones): {_rooms_text(f.bedrooms)}"
    if f.min_bathrooms:
        out["banheiros"] = f"Banheiros (baños): {f.min_bathrooms} ou mais"
    if f.price_min:
        out["preco_min"] = f"Preço mínimo: {f.price_min} €/mês"
    if f.price_max:
        out["preco_max"] = f"Preço máximo: {f.price_max} €/mês"
    if f.max_price_m2:
        out["preco_m2"] = f"Preço máximo por m²: {f.max_price_m2:g} €/m² (calcule: preço ÷ área do anúncio)"
    if f.contract != CONTRACT_ANY:
        out["contrato"] = f"Modalidade: {f.contract}"
    for extra in f.extras:
        out[f"extra:{extra}"] = f"{extra} ({EXTRA_PT.get(extra, '')})"
    return out
