"""Cifras de los informes de cierre 2026 (templates/reporte-cierre.html).

Entradas de config/campanas/<id>/:
  cierre.yaml               identidad, contenidos y textos (a mano; los textos citan cifras con {marcadores})
  cierre_datos.yaml         base de CreatorsWay (scripts/importar_cierre.py)
  cierre_publicas.yaml      cifras públicas leídas por Datalítica, por código de publicación
  cierre_paneles.yaml       panel privado del creador más reciente que la base (opcional)
  cierre_costos.yaml        pesos por visualización y por interacción, si CreatorsWay pidió mostrarlos (opcional)
  cierre_conversacion.yaml  comentarios clasificados (scripts/analizar_cierre.py)

Definiciones:
  visualizaciones  los reels suman Instagram y Facebook, como los reporta el panel del creador
  interacciones    me gusta + comentarios + compartidos + guardados (en historias, el total del panel). No suma
                   reposts ni YouTube.
  alcance          suma por publicación, no personas únicas
  cifra pública    solo reemplaza a la de la base si es mayor
"""
from __future__ import annotations

import re
from typing import Any

import yaml

from pipeline.metrics import fecha_corta
from pipeline.util.config import CAMPAIGNS_DIR, PROJECT_ROOT

PUBLICAS = ("v", "likes", "comments", "shares", "saves")
REDES = {"ig": "Reels", "tt": "TikTok", "st": "Historias", "yt": "YouTube Shorts"}


def combinar(p: dict[str, Any], pub: dict[str, Any] | None, panel: dict[str, Any] | None = None,
             correccion: dict[str, Any] | None = None) -> dict[str, Any]:
    """La pieza con la mayor cifra conocida de cada métrica pública; lo que nadie tiene sigue en None."""
    out = dict(p)
    for k in PUBLICAS:
        vals = [x for x in (p.get(k), (pub or {}).get(k)) if x is not None]
        out[k] = max(vals) if vals else None
    for k, x in (panel or {}).items():   # el panel privado más reciente también trae alcance y seguidores
        out[k] = max(x, out.get(k) or 0)
    return {**out, **(correccion or {})}   # errores de digitación de la base (cierre.yaml → correcciones)


def _s(ps: list[dict], k: str) -> int:
    return sum(p.get(k) or 0 for p in ps)


def interacciones(p: dict) -> int | None:
    if p["red"] == "st":
        return p.get("inter")
    if p["red"] == "yt":
        return None
    partes = [p.get(k) for k in ("likes", "comments", "shares", "saves")]
    if all(x is None for x in partes):
        return p.get("inter")
    suma = sum(x or 0 for x in partes)
    return suma if None not in partes else max(suma, p.get("inter") or 0)   # incompletas: vale el total del panel


def _contenido(slug: str, ps: list[dict], cid: str) -> dict:
    con_v = [p for p in ps if p["v"] is not None]
    img = f"assets/{cid}/cierre-{slug}.jpg"
    reel = next((p for p in ps if p["red"] == "ig"), ps[0])
    return {
        "slug": slug, "t": reel["titulo"], "marca": reel.get("marca"), "creador": reel.get("creador"),
        "f": fecha_corta(reel["fecha"]) if reel.get("fecha") else None, "img": img if (PROJECT_ROOT / img).exists() else None,
        "v": _s(ps, "v") if con_v else None, "alcance": _s(ps, "alcance"), "i": sum(interacciones(p) or 0 for p in ps),
        "saves": _s(ps, "saves"), "shares": _s(ps, "shares"), "comments": _s(ps, "comments"),
        "redes": [{"red": p["red"], "url": p.get("url"), "v": p["v"], "alcance": p.get("alcance"), "i": interacciones(p),
                   **{k: p.get(k) for k in ("likes", "comments", "shares", "saves", "newf")}} for p in ps],
    }


def _avance(meta: int, ps: list[dict]) -> dict:
    a, e = _s(ps, "alcance"), _s(ps, "alcance_estimado")
    return {"meta": meta, "alcance": a, "estimado": e, "pct": a / meta, "pct_observado": (a - e) / meta, "brecha": a - meta}


def _kpi(metas: list[dict], ps: list[dict]) -> dict | None:
    if not metas:
        return None
    creadores = []
    for c in dict.fromkeys(m["creador"] for m in metas):   # una vez por creadora, aunque trabaje para varias marcas
        suyas = [m for m in metas if m["creador"] == c]
        marcas = [m["marca"] for m in suyas]
        mis = [p for p in ps if p["creador"] == c and p["marca"] in marcas and not p.get("bono")]   # lo bonificado no cuenta para la meta
        creadores.append({"creador": c, "marcas": marcas, **_avance(sum(m["meta"] for m in suyas), mis)})
    con_meta = {(m["marca"], m["creador"]) for m in metas}
    mayor = max(ps, key=lambda p: p.get("alcance") or 0)   # ¿se cumple aun sin el video más viral?
    return {"creadores": creadores, "sin_mayor": (_s(ps, "alcance") - (mayor.get("alcance") or 0)) / sum(m["meta"] for m in metas),
            "mayor": mayor["titulo"], "acciones": sum(m["acciones"] for m in metas), **_avance(sum(m["meta"] for m in metas), [p for p in ps if (p["marca"], p["creador"]) in con_meta and not p.get("bono")])}


def vista(ps: list[dict], cid: str = "", metas: list[dict] | None = None) -> dict[str, Any]:
    """Todo lo que muestra una sección del informe, a partir de sus piezas."""
    fijos: dict[str, list[dict]] = {}
    for p in ps:
        if p["red"] != "st":
            fijos.setdefault(p["contenido"], []).append(p)
    contenidos = sorted((_contenido(s, x, cid) for s, x in fijos.items()), key=lambda c: -(c["v"] or 0))
    historias = [{"t": p["titulo"], "marca": p.get("marca"), "creador": p.get("creador"), "fecha": p["fecha"],
                  "f": p.get("f_texto") or fecha_corta(p["fecha"]), "v": p["v"] or 0,
                  **{k: p.get(k) for k in ("alcance", "alcance_estimado", "inter", "replies", "sticker", "visits")}}
                 for p in sorted((p for p in ps if p["red"] == "st"), key=lambda p: str(p["fecha"] or "9999"))]
    redes = []
    for k, nombre in REDES.items():
        r = [p for p in ps if p["red"] == k]
        if r:
            redes.append({"red": k, "nombre": nombre, "n": len(r), "v": _s(r, "v"), "alcance": _s(r, "alcance"),
                          "n_alcance": sum(p.get("alcance") is not None for p in r),
                          "i": sum(interacciones(p) or 0 for p in r), "newf": _s(r, "newf")})
    v = _s(ps, "v")
    return {
        "n": len(ps), "v": v, "alcance": _s(ps, "alcance"), "i": sum(interacciones(p) or 0 for p in ps),
        "saves": _s(ps, "saves"), "shares": _s(ps, "shares"), "comments": _s(ps, "comments"),
        "replies": _s(ps, "replies"), "sticker": _s(ps, "sticker"),
        "newf": sum(p.get("newf") or 0 for p in ps if p["red"] != "yt"),
        "alcance_completo": all(p.get("alcance") is not None for p in ps),
        "sin_vistas": sum(p["v"] is None for p in ps), "redes": redes, "contenidos": contenidos, "historias": historias,
        "kpi": _kpi(metas or [], ps),
    }


# ---------- textos con cifras ----------
def _miles(n: float) -> str:
    return f"{round(n):,}".replace(",", ".")


def _corto(n: float) -> str:
    if n >= 1e6:
        return f"{n / 1e6:.2f} M".replace(".", ",")
    return f"{round(n / 1e3)} mil" if n >= 1e4 else _miles(n)


def marcadores(vistas: dict[str, dict], conv: dict[str, dict]) -> dict[str, str]:
    """Cifras que pueden citar los textos: {todo_v}, {todo_salmon_pct}, {bucatti_com_antojo_pct}…"""
    m: dict[str, str] = {}
    for vk, v in vistas.items():
        for k in ("v", "alcance", "i", "saves", "shares", "comments", "replies", "sticker", "newf", "n"):
            m[f"{vk}_{k}"], m[f"{vk}_{k}_corto"] = _miles(v[k]), _corto(v[k])
        for r in v["redes"]:
            m[f"{vk}_{r['red']}_v"] = _corto(r["v"])
            m[f"{vk}_{r['red']}_pct"] = f"{r['v'] / v['v'] * 100:.0f} %"
        for c in v["contenidos"]:
            s = c["slug"].replace("-", "_")
            m[f"{vk}_{s}_v"], m[f"{vk}_{s}_saves"], m[f"{vk}_{s}_shares"] = _corto(c["v"] or 0), _miles(c["saves"]), _miles(c["shares"])
            for r in c["redes"]:
                m[f"{vk}_{s}_{r['red']}_v"] = _miles(r["v"] or 0)
            m[f"{vk}_{s}_pct"] = f"{(c['v'] or 0) / v['v'] * 100:.0f} %"
        for n in (2, 3):
            m[f"{vk}_top{n}_pct"] = f"{sum(c['v'] or 0 for c in v['contenidos'][:n]) / v['v'] * 100:.0f} %"
        if v["i"]:
            m[f"{vk}_saves_pct"] = f"{v['saves'] / v['i'] * 100:.0f} %"
        if v["kpi"]:
            for k in ("pct", "pct_observado"):
                m[f"{vk}_kpi_{k}"] = f"{v['kpi'][k] * 100:.1f} %".replace(".", ",")
            m[f"{vk}_kpi_brecha"], m[f"{vk}_kpi_estimado"] = _miles(abs(v["kpi"]["brecha"])), _miles(v["kpi"]["estimado"])
    for vk, c in conv.items():
        m[f"{vk}_com_n"], m[f"{vk}_com_fuera"] = _miles(c["n"]), _miles(c.get("duda_fuera", 0))
        for t in c["temas"]:
            m[f"{vk}_com_{t['k']}"], m[f"{vk}_com_{t['k']}_pct"] = _miles(t["n"]), f"{t['share'] * 100:.0f} %"
    return m


def llenar(x: Any, m: dict[str, str]) -> Any:
    if isinstance(x, str):
        return re.sub(r"[ \n]+", " ", re.sub(r"(\d) %", "\\1\u00a0%", x.format(**m))).strip()
    if isinstance(x, list):
        return [llenar(i, m) for i in x]
    if isinstance(x, dict):
        return {k: llenar(v, m) for k, v in x.items()}
    return x


def _yaml(cid: str, nombre: str) -> dict:
    f = CAMPAIGNS_DIR / cid / nombre
    return (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.exists() else {}


def build_data(client: dict[str, Any], cid: str) -> dict[str, Any]:
    cfg, pub = _yaml(cid, "cierre.yaml"), _yaml(cid, "cierre_publicas.yaml")
    conv = _yaml(cid, "cierre_conversacion.yaml").get("vistas", {})
    por_codigo = pub.get("publicaciones", {})
    paneles = _yaml(cid, "cierre_paneles.yaml").get("publicaciones", {})
    piezas = [combinar(p, por_codigo.get(p["codigo"]), paneles.get(p["codigo"]), (cfg.get("correcciones") or {}).get(p["codigo"])) for p in _yaml(cid, "cierre_datos.yaml")["piezas"]]
    metas = cfg.get("metas") or []
    vistas = {"todo": vista(piezas, cid, metas)}
    secciones = cfg.get("grupos") or cfg["marcas"]   # Canola se lee por grupo de creadores; las demás, por marca
    if len(secciones) > 1:
        for mk in secciones:
            vistas[mk["id"]] = vista([p for p in piezas if p["marca"] == mk["id"]], cid, [x for x in metas if x["marca"] == mk["id"]])
    return {
        "id": cid, "tipo": "cierre", "titulo": cfg["titulo"], "marcas": cfg["marcas"], "creadores": cfg["creadores"], "grupos": cfg.get("grupos"), "caso": cfg.get("caso"),
        "periodo": {k: str(x) for k, x in cfg["periodo"].items()}, "agencia": client["agencia"]["nombre"], "vistas": vistas, "conv": conv,
        "textos": llenar(cfg["textos"], marcadores(vistas, conv)), "corte": str(pub.get("capturado") or cfg["corte"]),
        "corte_base": str(cfg["corte"]), "sin_desglose": bool(cfg.get("sin_desglose")), "unidad_historias": cfg.get("unidad_historias", "historias"), "tabs": cfg["tabs"], "nota_costos": cfg.get("nota_costos", "Pesos colombianos."), "costos": _yaml(cid, "cierre_costos.yaml") or None, "inversion_pct": cfg.get("inversion_pct"), "inversion_cop": cfg.get("inversion_cop"),
    }
