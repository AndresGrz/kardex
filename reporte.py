"""Reporte de inventario en Excel (.xlsx). AISLADO: solo presentación.

Recibe los items que arma inventario.reporte_inventario() (mismo formato que
item_dict) y regresa los bytes del archivo. Qué items entran es regla de
inventario.py; aquí solo se decide cómo se ve cada celda:
  - En tránsito: None (Infor caído o apagado) -> "N/D", nunca 0.
  - Máx. y Uso / medida vacíos -> celda vacía (aquí vacío sí significa "no hay").
  - Todo texto se escribe como texto: un número de parte como 10594037 no se
    vuelve número y una descripción que empiece con "=" no se vuelve fórmula.
"""
import io
from datetime import date

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
ND = "N/D"
_ANCHO_MAX = 60

# (encabezado, valor de la celda a partir del item)
COLUMNAS = (
    ("Número de parte", lambda it: it["numero_parte"]),
    ("Almacén", lambda it: it["almacen"]),
    ("Descripción", lambda it: it["descripcion"]),
    ("Uso / medida", lambda it: it["marca_modelo_uso"]),
    ("Activo", lambda it: it["stock_activo"]),
    ("En tránsito", lambda it: ND if it["en_transito"] is None else it["en_transito"]),
    ("Mín.", lambda it: it["inventario_minimo"]),
    ("Máx.", lambda it: it["inventario_maximo"]),
    ("Obsoleto", lambda it: "Sí" if it["obsoleto"] else "No"),
)


def nombre_archivo(fecha: date, almacen: str | None = None, bajo_minimo: bool = False) -> str:
    """fecha = hoy en hora de Monterrey (no UTC). almacen None = los dos."""
    return (
        f"Kardex_Inventario_{almacen + '_' if almacen else ''}"
        f"{'BajoMinimo_' if bajo_minimo else ''}{fecha:%Y-%m-%d}.xlsx"
    )


def inventario_xlsx(items: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Inventario"
    anchos = [len(enc) for enc, _ in COLUMNAS]

    negritas = Font(bold=True)
    for col, (enc, _) in enumerate(COLUMNAS, start=1):
        ws.cell(row=1, column=col, value=enc).font = negritas

    for fila, it in enumerate(items, start=2):
        for col, (_, valor_de) in enumerate(COLUMNAS, start=1):
            valor = valor_de(it)
            if isinstance(valor, str):
                valor = ILLEGAL_CHARACTERS_RE.sub("", valor)
            celda = ws.cell(row=fila, column=col, value=valor)
            if isinstance(valor, str):
                celda.data_type = "s"  # nunca fórmula ni número
                celda.number_format = "@"
            elif isinstance(valor, int):
                celda.number_format = "0"
            if valor is not None:
                anchos[col - 1] = max(anchos[col - 1], len(str(valor)))

    for col, ancho in enumerate(anchos, start=1):
        ws.column_dimensions[ws.cell(row=1, column=col).column_letter].width = min(ancho + 2, _ANCHO_MAX)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
