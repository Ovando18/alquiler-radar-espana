"""Exportação dos resultados filtrados para CSV (UTF-8 com BOM, compatível com Excel) e XLSX."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

import pandas as pd

EXPORT_COLUMNS: dict[str, str] = {
    "portal": "Portal",
    "title": "Título",
    "price": "Preço (€/mês)",
    "size_m2": "Área (m²)",
    "price_m2": "€/m²",
    "bedrooms": "Quartos",
    "bathrooms": "Banheiros",
    "property_type": "Tipo",
    "contract": "Contrato",
    "location": "Localização",
    "extras_detected": "Extras detectados",
    "also_on": "Também em",
    "source": "Origem",
    "url": "URL",
}


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    cols = [c for c in EXPORT_COLUMNS if c in df.columns]
    out = df[cols].rename(columns=EXPORT_COLUMNS).copy()
    if "Origem" in out:
        out["Origem"] = out["Origem"].map({"real": "Portal", "demo": "Demonstração"}).fillna(out["Origem"])
    return out


def filename(stem: str, ext: str) -> str:
    return f"alquilerradar_{stem}_{datetime.now():%Y%m%d_%H%M}.{ext}"


def to_csv(df: pd.DataFrame) -> bytes:
    return prepare(df).to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")


def to_xlsx(df: pd.DataFrame, meta: dict[str, str] | None = None) -> bytes:
    data = prepare(df)
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        data.to_excel(writer, sheet_name="Imóveis", index=False)
        ws = writer.sheets["Imóveis"]
        _style_sheet(ws, data)
        if meta:
            pd.DataFrame(list(meta.items()), columns=["Parâmetro", "Valor"]).to_excel(
                writer, sheet_name="Pesquisa", index=False
            )
            _style_sheet(writer.sheets["Pesquisa"], None)
    return buffer.getvalue()


def _style_sheet(ws, data: pd.DataFrame | None) -> None:
    from openpyxl.styles import Alignment, Font, PatternFill

    header_fill = PatternFill("solid", fgColor="AA151B")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(vertical="center")
    ws.freeze_panes = "A2"
    for col in ws.columns:
        letter = col[0].column_letter
        width = max(len(str(c.value or "")) for c in col[:200])
        ws.column_dimensions[letter].width = min(max(10, width + 2), 60)
    if data is None:
        return
    ws.auto_filter.ref = ws.dimensions
    formats = {"Preço (€/mês)": '#,##0 "€"', "€/m²": '#,##0.00 "€"', "Área (m²)": "#,##0"}
    for idx, name in enumerate(data.columns, start=1):
        if name in formats:
            for row in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
                row[0].number_format = formats[name]
        if name == "URL":
            for row in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
                cell = row[0]
                if cell.value:
                    cell.hyperlink = str(cell.value)
                    cell.font = Font(color="1D4ED8", underline="single")
