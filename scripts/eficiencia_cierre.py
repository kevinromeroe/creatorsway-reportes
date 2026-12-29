#!/usr/bin/env python3
"""eficiencia_cierre.py — Costo por visualización y por interacción de un informe de cierre.

Uso:  python -m scripts.eficiencia_cierre bucatti-conzazoni-2026 "<Excel con la hoja Eficiencia de la inversión>" <salida.yaml FUERA del repo>
Para la hoja privada de la marca. Estos costos no van al repo ni al sitio (son públicos): multiplicados por las
visualizaciones dan la inversión.
Las visualizaciones y las interacciones son las del informe. Volver a correr si cambian las cifras.
"""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
import yaml

from pipeline.metrics_cierre import build_data
from pipeline.util.config import PROJECT_ROOT, load_client
from scripts.importar_excel import norm


def inversion(xlsx: Path) -> dict[str, float]:
    """{marca o 'todo': pesos} desde la fila «Inversión»."""
    rows = list(openpyxl.load_workbook(xlsx, data_only=True)["Eficiencia de la inversión"].iter_rows(values_only=True))
    cab = next(r for r in rows if norm(r[0]) == "indicador web")
    fila = next(r for r in rows if norm(r[0]) == "inversion")
    return {("todo" if norm(c) == "consolidado" else norm(c)): v for c, v in zip(cab[1:4], fila[1:4])}


def eficiencia(inv: dict[str, float], vistas: dict[str, dict]) -> dict[str, dict]:
    return {k: {"cpv": round(x / vistas[k]["v"]), "cpi": round(x / vistas[k]["i"])} for k, x in inv.items()}


def main() -> int:
    cid, xlsx, salida = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]).resolve()
    if PROJECT_ROOT in salida.parents:
        raise SystemExit("La salida debe quedar fuera del repo: el repo es público")
    r = eficiencia(inversion(xlsx), build_data(load_client(), cid)["vistas"])
    salida.write_text(
        "# Generado por scripts/eficiencia_cierre.py: pesos por visualización (cpv) y por interacción (cpi).\n"
        + yaml.safe_dump(r, sort_keys=False), encoding="utf-8")
    print("[OK]", cid, r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
