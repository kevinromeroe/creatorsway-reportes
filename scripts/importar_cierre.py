#!/usr/bin/env python3
"""importar_cierre.py — Pasa la base consolidada de cierre de CreatorsWay a cierre_datos.yaml.

Cada base tiene hojas distintas, así que hay un lector por campaña; todos entregan la misma lista de piezas:
    id, marca, creador, contenido (une el reel con su réplica), red (ig | tt | yt | st), fecha, titulo, url, codigo,
    v, alcance, alcance_estimado, likes, comments, shares, saves, inter (solo historias), replies, sticker, visits, newf
Lo que el Excel no trae queda en null, nunca en 0. Las visualizaciones de los reels incluyen Facebook.
El Excel no se versiona.

Uso:  python -m scripts.importar_cierre ilko-2026 "ruta/al/Excel.xlsx"
"""
from __future__ import annotations

import re
import sys
from datetime import date, datetime
from pathlib import Path

import openpyxl
import yaml

from pipeline.util.config import CAMPAIGNS_DIR
from scripts.importar_excel import norm


def filas(wb, hoja: str, primera: str) -> list[dict]:
    """Filas de una hoja como {encabezado normalizado: valor}; el encabezado es la fila que empieza en `primera`."""
    rows = list(wb[hoja].iter_rows(values_only=True))
    hi = next(i for i, r in enumerate(rows) if norm(r[0]) == primera)
    cab = [norm(c) for c in rows[hi]]
    out = []
    for r in rows[hi + 1:]:
        if r[0] in (None, "") or norm(r[0]) == "total":
            break
        out.append(dict(zip(cab, r)))
    return out


def num(v):
    if v in (None, ""):
        return None
    return int(v) if float(v).is_integer() else float(v)


def iso(v):
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    return str(v)[:10] if v else None


def codigo(url: str | None) -> str | None:
    m = re.search(r"/(?:reel|p|video|shorts)/([\w-]+)", url or "")
    return m.group(1) if m else None


def pieza(**k) -> dict:
    base = dict.fromkeys(("id", "marca", "creador", "contenido", "red", "fecha", "titulo", "url", "codigo", "v", "alcance",
                          "alcance_estimado", "likes", "comments", "shares", "saves", "inter", "replies", "sticker",
                          "visits", "newf"))
    return {**base, **k}


def klarens(wb, cfg) -> list[dict]:
    det = {r["id contenido"]: r for h in ("Instagram reels", "TikTok videos") for r in filas(wb, h, "id contenido")}
    hist = {r["id historia"]: r for r in filas(wb, "Instagram stories", "id historia")}
    out = []
    for r in filas(wb, "Consolidado 26 dic", "id unico"):
        pid, canal = r["id unico"], norm(r["canal"])
        red = {"meta": "ig", "tiktok": "tt", "instagram": "st", "youtube": "yt"}[canal]
        d, h = det.get(pid, {}), hist.get(pid, {})
        m = re.search(r"\d{4}-\d{2}-\d{2}", pid)
        slug = next((s for s, c in cfg["contenidos"].items() if norm(c["excel"]) == norm(r["contenido"])), None)
        url = (r["enlace"] or "").split("?")[0] or None
        out.append(pieza(
            id=pid, marca="klarens", creador="juan-food-time", red=red, contenido=None if red == "st" else slug,
            fecha=m.group(0) if m else None, titulo=(h.get("descripcion") or r["contenido"]), url=url,
            codigo=cfg["tiktok"].get(slug) if red == "tt" else codigo(url), v=num(r["vistas actuales"]),
            alcance=num(r["alcance actual"]), likes=num(d.get("me gusta")), comments=num(d.get("comentarios")),
            shares=num(d.get("compartidos")), saves=num(r["guardados"]), inter=num(h.get("interacciones")),
            replies=num(h.get("respuestas")), sticker=num(h.get("toques en sticker")), visits=num(h.get("visitas al perfil")),
            newf=num(r["subs youtube"] if red == "yt" else r["seguidores ig"])))
    return out


def ilko(wb, cfg) -> list[dict]:
    slug = {norm(c["excel"]): s for s, c in cfg["contenidos"].items()}
    out = []
    for red, hoja in (("ig", "Reels"), ("tt", "TikTok")):
        for r in filas(wb, hoja, "contenido"):
            s = slug[norm(r["contenido"])]
            cod = str(cfg["contenidos"][s][red])
            url = f"https://www.instagram.com/reel/{cod}/" if red == "ig" else f"https://www.tiktok.com/@recetasbyalexa/video/{cod}"
            ex = cfg["contenidos"][s].get(f"extra_{red}", {})
            out.append(pieza(
                id=f"{red}-{s}", marca="ilko", creador="recetas-by-alexa", red=red, contenido=s,
                fecha=iso(r.get("fecha real")) or str(cfg["contenidos"][s]["fecha_ig"]), titulo=r["contenido"], url=url, codigo=cod,
                v=num(r.get("vistas") or r.get("vistas del panel")), alcance=num(r.get("alcance o espectadores")),
                likes=num(r.get("me gusta y reacciones")) or ex.get("likes"), comments=num(r.get("comentarios")) or ex.get("comments"),
                shares=num(r.get("compartidos")) or ex.get("shares"), saves=num(r.get("guardados")) or ex.get("saves"),
                visits=num(r.get("visitas al perfil")), newf=num(r.get("nuevos seguidores"))))
    for r in filas(wb, "Stories", "cuadro"):
        out.append(pieza(
            id=f"st-{int(r['cuadro'])}", marca="ilko", creador="recetas-by-alexa", red="st", fecha=iso(r["fecha real"]),
            titulo=r["contenido"], v=num(r["vistas"]), alcance=num(r["alcance o espectadores"]), inter=num(r["interacciones"]),
            sticker=num(r["toques en stickers"]), visits=num(r["actividad del perfil"])))
    return out


def bucatti_conzazoni(wb, cfg) -> list[dict]:
    stick: dict[str, int] = {}
    for r in filas(wb, "Stories", "id contenido"):
        stick[r["id contenido"]] = stick.get(r["id contenido"], 0) + (num(r["toques sticker marca"]) or 0)
    creador = {"camila arias": "camila-arias"}
    out = []
    for r in filas(wb, "Contenido", "id contenido"):
        pid = r["id contenido"]
        red = {"reel": "ig", "tiktok": "tt", "story": "st"}[norm(r["formato"])]
        c = cfg["piezas"].get(pid, {})
        url = r["url publicacion"]
        out.append(pieza(
            id=pid, marca=norm(r["campana"]), creador=creador.get(norm(r["creadora"]), "paulina"), red=red,
            contenido=c.get("contenido"), titulo=c.get("titulo") or f"Historia de {r['campana']}", fecha=iso(r["fecha publicacion"]),
            url=url, codigo=str(c["codigo"]) if c.get("codigo") else codigo(url), v=num(r["visualizaciones"]),
            alcance=num(r["alcance reportable"]), alcance_estimado=num(r["alcance estimado"]) or None,
            likes=num(r["me gusta"]), comments=num(r["comentarios"]), shares=num(r["compartidos"]), saves=num(r["guardados"]),
            inter=num(r["interacciones para informe"]) if red == "st" else None, replies=num(r["respuestas story"]),
            sticker=stick.get(pid), visits=num(r["visitas perfil"]), newf=num(r["nuevos seguidores"])))
    return out


def premier(wb, cfg) -> list[dict]:
    creador = {norm(c["excel"]): c["id"] for c in cfg["creadores"]}
    out = []
    for r in filas(wb, "Detalle contenidos", "origen fila"):
        if norm(r["cuenta para resultados"]) != "si":
            continue
        fila = str(int(r["origen fila"]))
        c = cfg["piezas"].get(fila, {})
        red = "tt" if norm(r["plataforma"]) == "tiktok" else "st" if norm(r["contenido"]).startswith("historia") else "ig"
        cod = c.get("codigo")
        url = None if not cod else f"https://www.instagram.com/reel/{cod}/" if red == "ig" else f"https://www.tiktok.com/@{c['cuenta']}/video/{cod}"
        out.append({**pieza(id=fila, marca="premier", creador=creador[norm(r["talento"])], red=red, contenido=c.get("contenido"),
                            titulo=c.get("titulo") or "Historia de Premier", fecha=iso(r["fecha publicacion"]) or (str(c["fecha"]) if c.get("fecha") else None),
                            url=url, codigo=cod, v=num(r["views"]), alcance=num(r["alcance logrado"]), inter=num(r["interacciones"])),
                    "f_texto": c.get("f_texto")})
    return out


def canola(wb, cfg) -> list[dict]:
    """Une cada fila de la base con su creador, su código y su grupo (embajadores o micros + Jenn)."""
    camp = yaml.safe_load((CAMPAIGNS_DIR / "canola-2026" / "campana.yaml").read_text(encoding="utf-8"))
    pz = {p["excel"]: p for p in camp["piezas"]}
    hist = {h["excel"]: h["creador"] for h in camp["historias"]}
    grupo = {c: g["id"] for g in cfg["grupos"] for c in g["creadores"]}
    out = []
    for hoja, red in (("Instagram reels", "ig"), ("TikTok videos", "tt")):
        for r in filas(wb, hoja, "id contenido"):
            p = pz[r["id contenido"]]
            titulo = p["titulo"].replace(" (réplica)", "").replace(" al estilo griego", "")
            url = f"https://www.instagram.com/reel/{p['codigo']}/" if red == "ig" else (
                f"https://www.tiktok.com/@{next(c['tt'] for c in camp['creadores'] if c['id'] == p['creador'])}/video/{p['codigo']}")
            out.append({**pieza(id=r["id contenido"], marca=grupo[p["creador"]], creador=p["creador"], red=red,
                                contenido=norm(f"{p['creador']} {titulo}").replace(" ", "-"), titulo=titulo, fecha=iso(r["fecha publicacion"]), url=url,
                                codigo=str(p["codigo"]), v=num(r["visualizaciones"]), alcance=num(r.get("alcance / espectadores") or r.get("alcance / total espectadores")),
                                likes=num(r["me gusta"]), comments=num(r["comentarios"]), shares=num(r["compartidos"]), saves=num(r["guardados"])),
                        "bono": r["id contenido"] in cfg["bonificadas"]})
    for r in filas(wb, "Instagram stories", "id historia"):
        c = hist[r["id historia"]]
        out.append({**pieza(id=r["id historia"], marca=grupo[c], creador=c, red="st", titulo="Historia de Canola Life", fecha=iso(r["fecha"]),
                            v=num(r["visualizaciones"]), alcance=num(r["espectadores"]), inter=num(r["interacciones"]), replies=num(r["respuestas"]),
                            sticker=num(r["toques en sticker"]), visits=num(r["visitas al perfil"])), "bono": r["id historia"] in cfg["bonificadas"]})
    return out


LECTORES = {"canola-2026": canola, "premier-2026": premier, "klarens-2026": klarens, "ilko-2026": ilko, "bucatti-conzazoni-2026": bucatti_conzazoni}


def main() -> int:
    cid, xlsx = sys.argv[1], Path(sys.argv[2])
    cfg = yaml.safe_load((CAMPAIGNS_DIR / cid / "cierre.yaml").read_text(encoding="utf-8"))
    piezas = LECTORES[cid](openpyxl.load_workbook(xlsx, data_only=True), cfg)
    out = CAMPAIGNS_DIR / cid / "cierre_datos.yaml"
    out.write_text("# Generado por scripts/importar_cierre.py — no editar a mano.\n" + yaml.safe_dump(
        {"fuente": xlsx.name, "piezas": piezas}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"[OK] {cid}: {len(piezas)} piezas, {sum(p['v'] or 0 for p in piezas):,} visualizaciones")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
