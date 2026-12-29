#!/usr/bin/env python3
"""eficiencia_cierre.py — Costo por visualización y por interacción de un informe de cierre.

Uso:  python -m scripts.eficiencia_cierre bucatti-conzazoni-2026 "<Excel con la hoja Eficiencia de la inversión>"
Escribe cierre_costos.yaml, que es público. La inversión se lee del Excel (fuera del repo) y nunca se escribe, pero se puede
calcular con estos costos: correr solo si CreatorsWay pidió mostrarlos (Bucatti y Conzazoni, 29-dic-2026).
Las visualizaciones y las interacciones son las del informe. Volver a correr si cambian las cifras.
"""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
import yaml

from pipeline.metrics_cierre import build_data
from pipeline.util.config import CAMPAIGNS_DIR, load_client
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
    cid, xlsx = sys.argv[1], Path(sys.argv[2])
    r = eficiencia(inversion(xlsx), build_data(load_client(), cid)["vistas"])
    (CAMPAIGNS_DIR / cid / "cierre_costos.yaml").write_text(
        "# Generado por scripts/eficiencia_cierre.py: pesos por visualización (cpv) y por interacción (cpi).\n"
        + yaml.safe_dump(r, sort_keys=False), encoding="utf-8")
    print("[OK]", cid, r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
