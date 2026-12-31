#!/usr/bin/env python3
"""eficiencia_cierre.py — Costo por visualización y por interacción de un informe de cierre.

Uso:  python -m scripts.eficiencia_cierre bucatti-conzazoni-2026 "<Excel con la hoja Eficiencia de la inversión>" [--confirmada]
Escribe cierre_costos.yaml, que es público. La inversión se lee del Excel (fuera del repo) y nunca se escribe, pero se puede
calcular con estos costos: correr solo si CreatorsWay pidió mostrarlos (Bucatti y Conzazoni y KLAREN'S, 29-dic-2026).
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


def inversion(rows: list[tuple], confirmada: bool = False) -> dict[str, float]:
    """{marca o 'todo': pesos}. Una inversión «estimada» solo se acepta si ya la confirmaron (--confirmada)."""
    por_nombre = {norm(r[0]): r for r in rows if r[0]}
    if "inversion" in por_nombre:   # una columna por marca
        cab, fila = por_nombre["indicador web"], por_nombre["inversion"]
        return {("todo" if norm(c) == "consolidado" else norm(c)): v for c, v in zip(cab[1:4], fila[1:4])}
    fila = next((r for k, r in por_nombre.items() if k.startswith(("inversion de ", "inversion estimada") if confirmada else "inversion de ") and isinstance(r[1], (int, float))), None)
    if not fila:
        raise ValueError("La hoja no trae una inversión confirmada")
    return {"todo": fila[1]}


def pesos(x: float) -> float:
    return round(x) if x >= 10 else round(x, 1)


def eficiencia(inv: dict[str, float], vistas: dict[str, dict], por_alcance: bool = False) -> dict[str, dict]:
    return {k: {"cpv": pesos(x / vistas[k]["v"]), "cpi": pesos(x / vistas[k]["i"]),
                **({"cpa": pesos(x / vistas[k]["alcance"])} if por_alcance else {})} for k, x in inv.items()}


def por_grupo(rows: list[tuple]) -> dict[str, float]:
    """Canola: la tabla «Comparativo» trae la inversión de cada grupo."""
    nombres = {"embajadores + bonos": "embajadores", "micros + jenn": "micros", "campana total": "todo"}
    return {nombres[norm(r[0])]: r[1] for r in rows if r[0] and norm(r[0]) in nombres and isinstance(r[1], (int, float))}


def main() -> int:
    cid, xlsx = sys.argv[1], Path(sys.argv[2])
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    rows = list(wb[next(h for h in wb.sheetnames if h.startswith("Eficiencia"))].iter_rows(values_only=True))
    grupos = por_grupo(rows)
    r = eficiencia(grupos or inversion(rows, "--confirmada" in sys.argv), build_data(load_client(), cid)["vistas"], bool(grupos))
    (CAMPAIGNS_DIR / cid / "cierre_costos.yaml").write_text(
        "# Generado por scripts/eficiencia_cierre.py: pesos por visualización (cpv) y por interacción (cpi).\n"
        + yaml.safe_dump(r, sort_keys=False), encoding="utf-8")
    print("[OK]", cid, r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
