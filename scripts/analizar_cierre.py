#!/usr/bin/env python3
"""analizar_cierre.py — Clasifica los comentarios públicos de Instagram y TikTok de los informes de cierre.

Uso:  python -m scripts.analizar_cierre <id> <com-<id>.json> <ttc-comentarios.json> <sentimiento-<id>.json> [--muestra]
Entradas (no se versionan): Instagram, salida de ig_sin_sesion.py (modo comentarios); TikTok, {id del video:
{"comentarios": [{"t": texto, "l": me gusta, "c": es del creador}]}}, leído con Claude en Chrome. Escribe cierre_conversacion.yaml con cifras
agregadas y las citas elegidas en cierre.yaml (`citas`), sin usuarios. No cuenta a los creadores ni a las marcas.
Cada comentario queda en un solo tema: el primero de la lista que coincide.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from pipeline.util.config import CAMPAIGNS_DIR
from scripts.analizar_comentarios import EMOJI_HUMOR, EMOJI_POS, norm

PROPIAS = {"recetasbyalexa", "cocinailko_co", "juanfoodtime", "klarenscol", "a.lafresca", "camilaariasmarthe",
           "pastaconzazoni", "bucatticolombia", "premiercolombia", "tatanarroyo", "foggy.reposteria", "jeison_rodriguezchef", "_mateito",
           "colombiabiteclub", "luisatorres.co", "canola.life", "natyfarah", "b.eats___", "juliana.cocina", "chefanagalvis", "sebastian_coy",
           "juliaconsciente_mente", "yummy__journey", "cocinantop_", "susisouffle", "cocinadecasa_tatianaheld", "ximepastelera",
           "marce_cocina_", "patsmartinezl"}
SUERO = r"suero|\bsuer|sour cream|klaren"
REGLAS = [   # (tema, patrón, campañas donde aplica o None = todas)
    ("critica", r"veneno|toxic|canceri|cancer|inflama|grasa animal|manteca|aceites? vegetal|ultraprocesad|publicidad|anuncio|propaganda|me vendi|mucho aceite|puro aceite|mucha grasa|no usen aceite|lo peor|me perdiste|aceite de coco|montón de margarina|mejor mantequilla|con mantequilla", {"premier-2026", "canola-2026"}),
    ("marca", r"canola|esparcible|margarina|mantequilla", {"canola-2026"}),
    ("pedido", r"encurtid|curtidos|plato de colombia|ensenanos|para cuando|toca grabar|las cebollas", {"canola-2026"}),
    ("marca", r"premier|(buen|mejor|ese|gran) aceite|aceite.*(bueno|mejor|excelente|girasol|oliva)|tip de aceite|esparcible", {"premier-2026"}),
    ("origen", r"peru|venezuel|venezol|bolivi|ecuador|ecuatorian|argentin|mexic|chile|panama|cuba|puerto ric|dominican|brasil|es de aca|no es (de )?colombia|es (de )?colombia|100% colomb|colombiano eso|en cali|en medellin|costen|caleñ|calen|boyac|santander|nariñ|pastus|tolim|cachanga|originari|patrimonio|tradicional|asi no es|eso no es (una )?|arroz|mechada|desmechada|alverja|arveja|con huevo|cedula|le falto", {"premier-2026"}),
    ("dinamica", r"emoji|emogi|adivin|\bdm\b|bandeja de|mis mensajes|el mensaje|diente y besito|que (yo )?gane|mi premio|puedo participar|ya te etiquete", None),
    ("critica", r"alqueria|sinuano|malisimo|sabe (feo|mal)|solo (tiene|t) el nombre|no es suero costeno|creen que eso es suero|suero de verdad|"
                r"sin marca|no hay necesidad de procesar|propio suero|todo menos a|yogur griego, y te aseguro", {"klarens-2026"}),
    ("duda_producto", rf"^(?!.*(jamas imagine|no hay necesidad|sabor colombiano|me pueden ordenar|mejorch))(?=.*({SUERO}))"
                      r".*(\?|reemplaz|remplaz|cambi|no (lo )?(tengo|hay|consig|existe|encuentr)|donde|lo mismo|es lo que|para los que|"
                      r"\bque es|que era|en (el )?lugar|sustitu|consig|consegu|a (que|q) se refiere|obligatorio|pude leer)", {"klarens-2026"}),
    ("recomienda", r"homecenter|mercado ?libre", {"ilko-2026"}),
    ("compra", r"donde\b.*(sarten|zarten|olla)|(sarten|zarten).*donde se consig|como se llama el sarten", {"ilko-2026"}),
    ("compra", r"(precio|\bvale (la|esta|todo)\b|cuanto cuesta|que pre tiene|donde (puedo )?(compr|consig)|quiero esa tabla).*|necesit\w+ (este set|esas ollas|esa bateria)|\$ para la sarten", {"ilko-2026"}),
    ("compra", r"rappi|la quiero comprar|donde la (puedo|compr)|algun lugar|yo te la pago|quien me lo prepara|la puedo compar|mail one of these|necesito esa para manana", {"klarens-2026"}),
    ("compra", r"marca de (ollitas|procesador)|que marca", {"bucatti-conzazoni-2026"}),
    ("cocino", r"\b(la|lo|los) hice\b|acabo de hacer|hice (este|esta|esa receta)|confirmo que|me quedo (delicios|dur|crud)|fue mi comida|a mis invitados|no me quedaron|trate de hacer|desayune hoy", None),
    ("marca", r"ilko|esa olla se ve|este tipo se productos|el sarten nos|regalazo", {"ilko-2026"}),
    ("salud", r"\bfit\b|calori|carbo|\bdieta|dietetic|diabet|glucemic|triglicer|sodio|grasa|sello|saturada|kilos|saludable|macros|engord|infarto|etiquetas? negra|procesad|light|arterias|paro cardiaco|pancreas|gastro|diarrea|di a rrea|azucar y", {"klarens-2026"}),
    ("marca", rf"^(?!.*(sin marca|no hay necesidad|pueden ordenar|no es suero)).*((mejor|amo\b|orgullo|delici|encant|favorit|rico|secreto|papa de los|bueno|unico|top|toque|tapon|maximo|fav).*({SUERO})|({SUERO}).*(mejor|delici|encant|bueno|perfecto|tapon|top|rico|maximo|todo|uff|espectac|jaj)|orgullo vallenato|papa de los sueros|es dueno de la marca|sus helados|el kumis|valledupar presente)", {"klarens-2026"}),
    ("humor", r"tenedor|enedor|cubierto|celular|iphone|telefono|\biphone|\bcel\b|550|900 segundos|segundo\?|jajaj|jejej|olivia|otros 1[89]|falto 19|faltaton 19|diste uno|jugo de vaca|almas? de|\besposo|novio|coquita|toston|patacon|bacon", None),
    ("receta", r"\?|cantidad|cuant[oa]s?\b|temperatura|grados|reemplaz|a cambio de|tiempo de coccion|receta de|como (hago|hac)|crudo|crudisim|que (queso|carne|sazonador|mezcla|chorizo|salsa)|que tipo de|la mezcla|agrego|le (colo|falto)", None),
    ("antojo", r"ric[oaur]|deli|antoj|hambre|quiero|necesit|encant|amo+\b|espectacular|brutal|increi|perfect|divin|sabros|uf+|wo+w|wao|genial|excelente|\btop\b|favorit|se ve|lo hare|la hare|la haré|hacer|hagamos|hacemos|gracias|dios|omg|buen|ideaza|hermos|anotad|locura|bestia|quede loca|"
               r"\burge|vamos|tesa|de locos|apenas para|parche|noo+|erda|carajo|crack|receta favorita|lo guarde|provoca|olor|manos gloriosas|voy por el mio|guardar|se me hace agua|combo", None),
]
NOMBRES = {
    "canola-2026": {"marca": "Preguntan o hablan del producto", "critica": "Críticas al aceite o a la publicidad",
                    "pedido": "Piden otra receta"},
    "premier-2026": {"origen": "Debate: de dónde es el plato y cómo se prepara", "marca": "Hablan del aceite o de Premier",
                     "critica": "Críticas al aceite o a la publicidad"},
    "klarens-2026": {"duda_producto": "Qué es el suero costeño, dónde se consigue o con qué reemplazarlo", "marca": "Elogios al suero y a KLAREN'S",
                     "critica": "Prefieren otro suero o no les gusta este",
                     "compra": "Quieren comprar el plato ya hecho", "salud": "Calorías y debate sobre si es fit"},
    "ilko-2026": {"compra": "Quieren comprar: precio y dónde conseguirlo", "marca": "Elogios a ILKO y sus productos",
                  "recomienda": "Le dicen a otros dónde comprar",
                  "dinamica": "Participación en el sorteo"},
    "bucatti-conzazoni-2026": {"compra": "Preguntan por marcas de utensilios"},
}
COMUNES = {"antojo": "Antojo y elogio a la receta", "receta": "Preguntas sobre la receta", "humor": "Humor y detalles del video",
           "cocino": "Ya la prepararon", "dinamica": "Dinámica de emojis de las historias"}


FUERA = re.compile(r"argentin|costa rica|mexico|espana|europa|\brd\b|peru|\busa\b|estados unidos|exterior|extranjero|ecuador|pais|fuera|"
                   r"no somos de colombia|no estoy en colombia|aca no|otro lado|donde vivo")


def tema(texto: str, cid: str) -> str:
    n = norm(texto)
    sin_menciones = re.sub(r"@\S+", "", n).strip()
    if not re.search(r"[a-z]", sin_menciones):
        if set(texto) & EMOJI_HUMOR:
            return "humor"
        return "antojo" if set(texto) & EMOJI_POS else "otros"
    for t, patron, donde in REGLAS:
        if (donde is None or cid in donde) and re.search(patron, sin_menciones + (" ?" if "?" in texto and "?" not in sin_menciones else "")):
            return t
    return "antojo" if set(texto) & EMOJI_POS else "otros"


def unificar(ig: list[dict], tt: dict[str, dict], por: dict[str, dict]) -> list[dict]:
    """Comentarios del público de las dos redes con su pieza; sin creadores, marcas ni textos vacíos."""
    out = [{"texto": c.get("text") or "", "me_gusta": c.get("likesCount") or 0, "pieza": por[c["postUrl"].rstrip("/").split("/")[-1]]}
           for c in ig if c["ownerUsername"] not in PROPIAS]
    out += [{"texto": c["t"] or "", "me_gusta": c["l"], "pieza": por[k]}
            for k, v in tt.items() if k in por for c in v["comentarios"] if not c["c"]]
    return [{**c, "texto": " ".join(c["texto"].split())} for c in out if c["texto"].strip()]


def balanza(sentimientos) -> dict[str, int]:
    c = Counter(sentimientos)
    return {k: c[k] for k in ("p", "n", "x")}   # positivo, neutro, negativo


def resumir(items: list[tuple[str, str, str, str]], nombres: dict[str, str], citas: list[dict]) -> dict:
    """items: (tema, texto, sentimiento, contenido) de cada comentario."""
    c = Counter(i[0] for i in items)
    n = len(items)
    fuera = sum(t == "duda_producto" and bool(FUERA.search(norm(x)) or "🇺🇸" in x) for t, x, _, _ in items)
    return {"n": n, "balanza": balanza(i[2] for i in items),
            "por_contenido": {s: balanza(i[2] for i in items if i[3] == s) for s in dict.fromkeys(i[3] for i in items)},
            "duda_fuera": fuera, "otros": c["otros"], "citas": citas,
            "temas": [{"k": k, "label": nombres[k], "n": v, "share": v / n, "balanza": balanza(i[2] for i in items if i[0] == k)}
                      for k, v in c.most_common() if k != "otros"]}


def mas_apoyado(coms: list[dict], sentimiento: dict[str, str]) -> dict:
    """El comentario con más me gusta que no sea negativo, sin menciones a otras cuentas."""
    c = max((c for c in coms if sentimiento[c["texto"]] != "x"), key=lambda c: c["me_gusta"])
    return {"texto": re.sub(r"@\S+\s*", "", c["texto"]).strip(), "me_gusta": c["me_gusta"], "pieza": c["pieza"]["titulo"], "red": c["pieza"]["red"]}


def destacado(coms: list[dict], sentimiento: dict[str, str]) -> dict | None:
    """Comentario para mostrar en cada publicación: el de más me gusta si tiene al menos 20; si no, el positivo más apoyado."""
    aptos = [c for c in coms if (s := sentimiento[c["texto"]]) == "p" or (s == "n" and c["me_gusta"] >= 20)]
    con_palabras = [c for c in aptos if len(re.findall(r"[^\W\d_]", re.sub(r"@\S+", "", c["texto"]))) >= 8]
    if not (con_palabras or aptos):
        return None
    c = max(con_palabras or aptos, key=lambda c: (c["me_gusta"], sentimiento[c["texto"]] == "p", min(len(c["texto"]), 80)))
    return {"texto": re.sub(r"@\S+\s*", "", c["texto"]).strip(), "me_gusta": c["me_gusta"], "red": c["pieza"]["red"]}


def main() -> int:
    cid, archivo_ig, archivo_tt = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    sentimiento = json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))
    cfg = yaml.safe_load((CAMPAIGNS_DIR / cid / "cierre.yaml").read_text(encoding="utf-8"))
    piezas = yaml.safe_load((CAMPAIGNS_DIR / cid / "cierre_datos.yaml").read_text(encoding="utf-8"))["piezas"]
    por = {p["codigo"]: p for p in piezas if p["red"] in ("ig", "tt")}
    nombres = {**COMUNES, **NOMBRES[cid]}
    coms = unificar(json.loads(archivo_ig.read_text(encoding="utf-8"))["comentarios"],
                    json.loads(archivo_tt.read_text(encoding="utf-8")), por)
    grupos: dict[str, list] = defaultdict(list)
    for c in coms:
        item = (tema(c["texto"], cid), c["texto"], sentimiento[c["texto"]], c["pieza"]["contenido"])
        grupos["todo"].append(item)
        if len(cfg.get("grupos") or cfg["marcas"]) > 1:
            grupos[c["pieza"]["marca"]].append(item)
    me_gusta = Counter()
    for c in coms:
        for g in ("todo", c["pieza"]["marca"]):
            me_gusta[g] += c["me_gusta"]
    vistas = {}
    for g, items in grupos.items():
        citas = []
        omitir = cfg.get("omitir_destacados") or []
        del_grupo = [c for c in coms if g in ("todo", c["pieza"]["marca"]) and c["texto"] not in omitir]
        for q in (cfg.get("citas") or {}).get(g, []):
            c = next(x for x in coms if q["texto"] in x["texto"])   # la cita (completa o un fragmento) debe existir tal cual
            citas.append({**q, "me_gusta": c["me_gusta"], "pieza": c["pieza"]["titulo"], "red": c["pieza"]["red"]})
        vistas[g] = {**resumir(items, nombres, citas), "me_gusta": me_gusta[g],
                     "destacados": {s: destacado([c for c in del_grupo if c["pieza"]["contenido"] == s], sentimiento)
                                    for s in dict.fromkeys(c["pieza"]["contenido"] for c in del_grupo)},
                     "mas_apoyado": mas_apoyado([c for c in coms if g in ("todo", c["pieza"]["marca"])], sentimiento)}
    (CAMPAIGNS_DIR / cid / "cierre_conversacion.yaml").write_text(
        "# Generado por scripts/analizar_cierre.py — no editar a mano. Sin nombres de usuario.\n"
        + yaml.safe_dump({"vistas": vistas}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    for g, v in vistas.items():
        print(g, v["n"], {t["k"]: t["n"] for t in v["temas"]}, "balanza", v["balanza"], "dudas desde fuera", v["duda_fuera"])
    if "--muestra" in sys.argv:
        por_tema = defaultdict(list)
        for t, x, _, _ in grupos["todo"]:
            por_tema[t].append(x[:88])
        for t, xs in por_tema.items():
            print(f"\n== {t} ({len(xs)})\n" + " · ".join(xs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
