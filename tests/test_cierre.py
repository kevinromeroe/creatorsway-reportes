"""Informes de cierre 2026 (KLAREN'S, ILKO, Bucatti y Conzazoni): el importador cuadra con los totales del Excel
de CreatorsWay y las cifras públicas solo pueden subir."""
import unittest

import yaml

from pipeline.metrics_cierre import build_data, combinar, interacciones, vista
from pipeline.util.config import CAMPAIGNS_DIR, load_client
from scripts.eficiencia_cierre import eficiencia, inversion


def datos(cid):
    return yaml.safe_load((CAMPAIGNS_DIR / cid / "cierre_datos.yaml").read_text(encoding="utf-8"))["piezas"]


def suma(ps, k, **filtro):
    return sum(p.get(k) or 0 for p in ps if all(p[a] == b for a, b in filtro.items()))


class Cuadre(unittest.TestCase):
    """Lo importado, sin cifras públicas, da los totales que escribió CreatorsWay en su Excel."""

    def test_klarens(self):
        ps = datos("klarens-2026")
        self.assertEqual(len(ps), 28)
        self.assertEqual(suma(ps, "v"), 14_952_157)
        self.assertEqual(suma(ps, "alcance"), 9_361_352)
        self.assertEqual(suma(ps, "v", red="yt"), 540_327)
        self.assertEqual(suma(ps, "v", red="st"), 785_724)

    def test_ilko(self):
        ps = datos("ilko-2026")
        self.assertEqual(len(ps), 25)
        self.assertEqual(suma(ps, "v"), 2_263_692)
        self.assertEqual(suma(ps, "alcance", red="ig"), 816_450)
        self.assertEqual(suma(ps, "inter", red="st"), 110)
        self.assertEqual(suma(ps, "sticker"), 451)

    def test_bucatti_conzazoni(self):
        ps = datos("bucatti-conzazoni-2026")
        self.assertEqual(len(ps), 25)
        self.assertEqual(suma(ps, "alcance", marca="conzazoni"), 205_699)
        self.assertEqual(suma(ps, "alcance", marca="bucatti"), 100_126)
        self.assertEqual(suma(ps, "alcance_estimado"), 8_257)
        self.assertEqual(suma(ps, "v"), 389_875)


class CuadrePremier(unittest.TestCase):
    def test_premier(self):
        ps = datos("premier-2026")
        self.assertEqual(len(ps), 46)
        self.assertEqual(suma(ps, "v"), 25_027_395)
        self.assertEqual(suma(ps, "alcance"), 10_372_051)
        self.assertEqual(suma(ps, "inter"), 3_689_000)
        self.assertEqual(suma(ps, "alcance", creador="juan-food-time"), 6_938_168)


class CuadreCanola(unittest.TestCase):
    def test_canola_cuadra_con_la_guia(self):
        ps = datos("canola-2026")
        self.assertEqual((len(ps), suma(ps, "alcance"), suma(ps, "v")), (30, 1_267_938, 1_597_052))
        self.assertEqual((suma(ps, "alcance", marca="embajadores"), suma(ps, "alcance", marca="micros")), (835_195, 432_743))
        self.assertEqual(suma(ps, "alcance", bono=True), 156_978)

    def test_las_bonificaciones_suman_al_alcance_pero_no_a_la_meta(self):
        ps = datos("canola-2026")
        metas = yaml.safe_load((CAMPAIGNS_DIR / "canola-2026" / "cierre.yaml").read_text(encoding="utf-8"))["metas"]
        v = vista(ps, "canola-2026", metas)
        self.assertEqual((v["alcance"], v["kpi"]["alcance"], v["kpi"]["meta"]), (1_267_938, 1_110_960, 760_500))
        self.assertEqual(round(v["kpi"]["pct"], 3), 1.461)


class Reglas(unittest.TestCase):
    def test_la_cifra_publica_solo_sube_y_nunca_borra(self):
        p = {"id": "a", "codigo": "X", "red": "tt", "v": 100, "likes": 9, "comments": None, "alcance": 80}
        r = combinar(p, {"v": 90, "likes": 12, "comments": 3, "shares": None})
        self.assertEqual((r["v"], r["likes"], r["comments"], r["alcance"]), (100, 12, 3, 80))
        self.assertIsNone(r["shares"])

    def test_el_panel_del_creador_tambien_actualiza_el_alcance(self):
        p = {"id": "a", "codigo": "X", "red": "tt", "v": 100, "alcance": 80, "newf": 3}
        r = combinar(p, {"v": 120}, {"v": 110, "alcance": 95, "newf": 1})
        self.assertEqual((r["v"], r["alcance"], r["newf"]), (120, 95, 3))

    def test_las_interacciones_publicas_completas_mandan_sobre_el_total_del_panel(self):
        tt = {"red": "tt", "inter": 2_869_357, "likes": 294_100, "comments": 1_352, "shares": 46_200, "saves": 86_456}
        self.assertEqual(interacciones(tt), 428_108)          # la base de Premier trae un dígito de más
        ig = {"red": "ig", "inter": 900, "likes": 500, "comments": 20, "shares": None, "saves": None}
        self.assertEqual(interacciones(ig), 900)              # sin guardados ni compartidos vale el total del panel
        self.assertEqual(interacciones({"red": "ig", "inter": None, "likes": 5, "comments": 1, "shares": 2, "saves": 3}), 11)

    def test_una_correccion_manual_reemplaza_a_la_base_y_a_lo_publico(self):
        p = {"id": "a", "codigo": "X", "red": "tt", "v": 5, "comments": 1099}
        self.assertEqual(combinar(p, {"comments": 61}, None, {"comments": 61})["comments"], 61)

    def test_un_dato_que_falta_no_es_cero(self):
        v = vista([{"id": "a", "red": "tt", "contenido": "c", "titulo": "C", "v": None, "alcance": 5, "likes": None,
                    "comments": None, "shares": None, "saves": None}])
        self.assertIsNone(v["contenidos"][0]["v"])
        self.assertEqual(v["sin_vistas"], 1)


class Informes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = {c: build_data(load_client(), c) for c in ("klarens-2026", "ilko-2026", "bucatti-conzazoni-2026")}

    def test_cada_vista_suma_lo_mismo_por_red_y_por_pieza(self):
        for d in self.d.values():
            for v in d["vistas"].values():
                self.assertEqual(v["v"], sum(r["v"] for r in v["redes"]))
                self.assertEqual(v["v"], sum(c["v"] or 0 for c in v["contenidos"]) + sum(h["v"] for h in v["historias"]))

    def test_las_marcas_se_leen_por_separado(self):
        vs = self.d["bucatti-conzazoni-2026"]["vistas"]
        self.assertEqual(vs["todo"]["v"], vs["bucatti"]["v"] + vs["conzazoni"]["v"])
        self.assertEqual(round(vs["bucatti"]["kpi"]["pct"], 3), 1.151)
        self.assertEqual(round(vs["conzazoni"]["kpi"]["pct"], 3), 1.409)   # con el panel del 28-dic
        self.assertEqual(round(vs["conzazoni"]["kpi"]["pct_observado"], 3), 1.369)

    def test_todas_las_vistas_tienen_balanza_y_cuadra(self):
        for d in self.d.values():
            for k in d["vistas"]:
                c = d["conv"][k]
                self.assertEqual(sum(c["balanza"].values()), c["n"])
                self.assertGreater(c["me_gusta"], 0)
                self.assertEqual(sum(sum(b.values()) for b in c["por_contenido"].values()), c["n"])

    def test_los_comentarios_por_contenido_suman_el_total(self):
        for d in self.d.values():
            for v in d["vistas"].values():
                self.assertEqual(sum(c["comments"] for c in v["contenidos"]), v["comments"])
                for c in v["contenidos"]:
                    self.assertEqual(c["comments"], sum(r["comments"] or 0 for r in c["redes"]))

    def test_la_eficiencia_muestra_costos_por_resultado_sin_la_inversion(self):
        self.assertEqual(eficiencia({"todo": 1000}, {"todo": {"v": 50, "i": 3}}), {"todo": {"cpv": 20, "cpi": 333}})
        d = self.d["bucatti-conzazoni-2026"]
        k = d["vistas"]["todo"]["kpi"]
        self.assertEqual((round(k["pct"] - 1, 2), round(1 - 1 / k["pct"], 2)), (0.33, 0.25))
        self.assertEqual({m: d["vistas"][m]["kpi"]["acciones"] for m in ("todo", "conzazoni", "bucatti")}, {"todo": 25, "conzazoni": 16, "bucatti": 9})
        for x in self.d.values():
            self.assertNotRegex(str(x), r"inversi[oó]n['\"]?:")
        self.assertEqual({m: set(c) for m, c in d["costos"].items()}, {m: {"cpv", "cpi"} for m in ("todo", "conzazoni", "bucatti")})
        self.assertEqual(set(self.d["klarens-2026"]["costos"]), {"todo"})
        self.assertEqual(self.d["ilko-2026"]["costos"], {"todo": {"cpv": 5.3, "cpi": 64}})   # inversión confirmada el 29-dic

    def test_los_costos_por_alcance_solo_salen_cuando_se_piden(self):
        r = eficiencia({"todo": 1000}, {"todo": {"v": 50, "i": 4, "alcance": 40}}, por_alcance=True)
        self.assertEqual(r, {"todo": {"cpv": 20, "cpi": 250, "cpa": 25}})

    def test_ningun_informe_habla_de_roi_ni_emv(self):
        for d in self.d.values():   # CreatorsWay: no aplican (29-dic-2026)
            self.assertNotRegex(str(d), r"\b(ROI|EMV)\b|retorno de la inversi[oó]n|valor (equivalente|medi[aá]tico)")

    def test_los_costos_pequenos_llevan_un_decimal(self):
        self.assertEqual(eficiencia({"todo": 1000}, {"todo": {"v": 300, "i": 20}}), {"todo": {"cpv": 3.3, "cpi": 50}})

    def test_lee_la_inversion_de_cada_formato_y_no_acepta_una_estimada(self):
        marcas = [("Indicador web", "Conzazoni", "Bucatti", "Consolidado"), ("Inversión", 10, 5, 15)]
        self.assertEqual(inversion(marcas), {"conzazoni": 10, "bucatti": 5, "todo": 15})
        self.assertEqual(inversion([("Indicadores para la web", "Resultado"), ("Inversión de seis meses", 50)]), {"todo": 50})
        with self.assertRaises(ValueError):
            inversion([("Inversión estimada (COP)", 12)])
        self.assertEqual(inversion([("Inversión estimada (COP)", 12)], confirmada=True), {"todo": 12})

    def test_la_meta_se_muestra_una_vez_por_creadora(self):
        vs = self.d["bucatti-conzazoni-2026"]["vistas"]
        cs = {c["creador"]: c for c in vs["todo"]["kpi"]["creadores"]}
        self.assertEqual(len(vs["todo"]["kpi"]["creadores"]), 2)
        self.assertEqual((cs["camila-arias"]["alcance"], cs["camila-arias"]["meta"]), (265_936, 174_000))
        self.assertEqual(round(cs["camila-arias"]["pct"], 3), 1.528)
        self.assertEqual(cs["camila-arias"]["marcas"], ["conzazoni", "bucatti"])
        self.assertEqual((round(cs["paulina"]["pct"], 3), round(cs["paulina"]["pct_observado"], 3)), (1.048, 0.979))
        self.assertEqual([c["alcance"] for c in vs["bucatti"]["kpi"]["creadores"]], [100_126])

    def test_ilko_muestra_acumulados_sin_meta(self):
        d = self.d["ilko-2026"]
        self.assertIsNone(d["vistas"]["todo"]["kpi"])
        self.assertNotIn("cumpli", str(d["textos"]).lower())

    def test_los_textos_no_dejan_marcadores_sin_llenar(self):
        for d in self.d.values():
            self.assertNotRegex(str(d["textos"]), r"\{\w*\}")


if __name__ == "__main__":
    unittest.main()
