"""Reportes en Excel (.xlsx). AISLADO: solo presentación.

Qué filas entran a cada reporte es regla de inventario.py; aquí solo se decide
cómo se ve cada celda:
  - Inventario (items de inventario.reporte_inventario(), formato de item_dict):
      En tránsito None (Infor caído o apagado) -> "N/D", nunca 0.
      Máx. y Uso / medida vacíos -> celda vacía (aquí vacío sí significa "no hay").
  - Movimientos (filas de inventario.reporte_movimientos()): hojas Entradas,
    Salidas, Ajustes y Todos; el Tipo va con color (traslados en morado).
  - Todo texto se escribe como texto: un número de parte como 10594037 no se
    vuelve número y una descripción que empiece con "=" no se vuelve fórmula.
"""
import io
from datetime import date, datetime

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
ND = "N/D"
_ANCHO_MAX = 60
_FORMATO_FECHA = "dd/mm/yyyy hh:mm"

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

COLUMNAS_MOVIMIENTOS = (
    ("Fecha", lambda f: f["fecha"]),
    ("Número de parte", lambda f: f["numero_parte"]),
    ("Cantidad", lambda f: f["cantidad"]),
    ("Stock resultante", lambda f: f["stock_resultante"]),
    ("Almacén", lambda f: f["almacen"]),
    ("Tipo", lambda f: f["tipo"]),
    ("Motivo", lambda f: f["motivo"]),
    ("Usuario", lambda f: f["usuario"]),
)
_COL_TIPO = 6

# Color del texto de Tipo: entradas verde, salidas rojo, ajustes azul, traslados morado.
COLOR_TIPO = {
    "Entrada": "15803D",
    "Salida": "B91C1C",
    "Ajuste": "1D4ED8",
    "Traslado entrada": "7E22CE",
    "Traslado salida": "7E22CE",
}

# Hojas del reporte de movimientos (en este orden): nombre -> tipos que entran.
HOJAS_MOVIMIENTOS = (
    ("Entradas", {"Entrada", "Traslado entrada"}),
    ("Salidas", {"Salida", "Traslado salida"}),
    ("Ajustes", {"Ajuste"}),
    ("Todos", None),  # None = todas las filas
)


def nombre_archivo(fecha: date, almacen: str | None = None, bajo_minimo: bool = False) -> str:
    """fecha = hoy en hora de Monterrey (no UTC). almacen None = los dos."""
    return (
        f"Kardex_Inventario_{almacen + '_' if almacen else ''}"
        f"{'BajoMinimo_' if bajo_minimo else ''}{fecha:%Y-%m-%d}.xlsx"
    )


def nombre_movimientos(desde: date, hasta: date) -> str:
    """Kardex_Movimientos_01-12-26_a_02-12-26.xlsx (día-mes-año de dos dígitos)."""
    return f"Kardex_Movimientos_{desde:%d-%m-%y}_a_{hasta:%d-%m-%y}.xlsx"


def _llenar_hoja(ws, columnas, filas, estilo=None) -> None:
    """Encabezados en negritas, una fila por registro, anchos, primera fila
    congelada y autofiltro. estilo(fila, col, celda) da formato extra."""
    anchos = [len(enc) for enc, _ in columnas]
    negritas = Font(bold=True)
    for col, (enc, _) in enumerate(columnas, start=1):
        ws.cell(row=1, column=col, value=enc).font = negritas

    for n, registro in enumerate(filas, start=2):
        for col, (_, valor_de) in enumerate(columnas, start=1):
            valor = valor_de(registro)
            if isinstance(valor, str):
                valor = ILLEGAL_CHARACTERS_RE.sub("", valor)
            celda = ws.cell(row=n, column=col, value=valor)
            if isinstance(valor, str):
                celda.data_type = "s"  # nunca fórmula ni número
                celda.number_format = "@"
                largo = len(valor)
            elif isinstance(valor, datetime):
                celda.number_format = _FORMATO_FECHA
                largo = len(_FORMATO_FECHA)
            elif isinstance(valor, int):
                celda.number_format = "0"
                largo = len(str(valor))
            else:
                largo = 0
            anchos[col - 1] = max(anchos[col - 1], largo)
            if estilo:
                estilo(registro, col, celda)

    for col, ancho in enumerate(anchos, start=1):
        ws.column_dimensions[ws.cell(row=1, column=col).column_letter].width = min(ancho + 2, _ANCHO_MAX)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def _guardar(wb: Workbook) -> bytes:
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def inventario_xlsx(items: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Inventario"
    _llenar_hoja(ws, COLUMNAS, items)
    return _guardar(wb)


def _color_tipo(fila: dict, col: int, celda) -> None:
    if col == _COL_TIPO:
        celda.font = Font(color=COLOR_TIPO[fila["tipo"]])


def movimientos_xlsx(filas: list[dict]) -> bytes:
    """filas ya ordenadas de la más vieja a la más reciente; cada hoja conserva el orden."""
    wb = Workbook()
    wb.remove(wb.active)
    for nombre, tipos in HOJAS_MOVIMIENTOS:
        ws = wb.create_sheet(nombre)
        _llenar_hoja(
            ws, COLUMNAS_MOVIMIENTOS,
            [f for f in filas if tipos is None or f["tipo"] in tipos],
            _color_tipo,
        )
    return _guardar(wb)
