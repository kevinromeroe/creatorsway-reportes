#!/usr/bin/env python3
"""publicas_cierre.py — Pasa las lecturas públicas (Instagram, TikTok y YouTube) a cierre_publicas.yaml.

Uso:  python -m scripts.publicas_cierre <id> <fecha> <carpeta con las lecturas>
Lee ig-*.json (ig_interno.py), tt-*.json (tiktok_sin_sesion.py) y yt*.json (redes_internas.py). Solo guarda las
publicaciones de la campaña. Lo que no se pudo leer no aparece: el informe conserva la cifra de la base.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

from pipeline.util.config import CAMPAIGNS_DIR


def leer(carpeta: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for f in sorted(carpeta.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if f.name.startswith("tt-"):
            for k, v in d["leidos"].items():
                out[k] = {"v": v.get("vistas"), "likes": v.get("me_gusta"), "comments": v.get("comentarios"),
                          "shares": v.get("compartidos"), "saves": v.get("guardados")}
        elif f.name.startswith(("ig-", "yt")) and isinstance(d.get("publicaciones"), dict):
            for k, v in d["publicaciones"].items():
                out[k] = {n: int(v[o]) if v.get(o) is not None else None
                          for n, o in (("v", "views"), ("likes", "likes"), ("comments", "comments"))}
    return out


def main() -> int:
    cid, fecha, carpeta = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    piezas = yaml.safe_load((CAMPAIGNS_DIR / cid / "cierre_datos.yaml").read_text(encoding="utf-8"))["piezas"]
    lecturas = leer(carpeta)
    codigos = [p["codigo"] for p in piezas if p["codigo"]]
    pubs = {c: lecturas[c] for c in codigos if c in lecturas}
    (CAMPAIGNS_DIR / cid / "cierre_publicas.yaml").write_text(
        "# Generado por scripts/publicas_cierre.py. Instagram: solo Instagram, sin Facebook.\n"
        + yaml.safe_dump({"capturado": fecha, "publicaciones": pubs}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"[OK] {cid}: {len(pubs)} de {len(codigos)} publicaciones. Sin leer: {[c for c in codigos if c not in pubs]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
