"""Clasificación de comentarios de los informes de cierre: casos reales de Instagram y TikTok."""
import unittest

from scripts.analizar_cierre import FUERA, destacado, mas_apoyado, norm, resumir, tema, unificar
from scripts.sentimiento_cierre import leer_respuesta


class Temas(unittest.TestCase):
    CASOS = {
        "klarens-2026": [("Estoy en México. Por cuál se reemplaza el suero costeño?", "duda_producto"),
                         ("En serio creen que eso es suero costeño? JAJAJAJAJA", "critica"), ("es mejor el de alqueria", "critica"),
                         ("El suero Klarens es el tapón del frasco🤤🤤", "marca"), ("exceso de sodio...", "salud"),
                         ("que le pasó al tenedor?", "humor"), ("La hice!!! 🙌 es deliciosa", "cocino"), ("@", "otros")],
        "ilko-2026": [("porfavor donde comprar los sartenes", "compra"), ("como se llama el sartén?", "compra"),
                      ("DONDE CONSIGO LOS ZARTENES GRACIAS", "compra"), ("de dónde es la mezcla", "receta"), ("en homecenter", "recomienda"), ("MercadoLibre", "recomienda"),
                      ("Vale ya aprendí ahora me falta conseguir a el esposo 😄", "humor")],
        "bucatti-conzazoni-2026": [("Se ve deli", "antojo"), ("El pollo lo sellaste y luego lo cocinaste en agua?", "receta")],
    }

    def test_casos_reales(self):
        for cid, casos in self.CASOS.items():
            for texto, esperado in casos:
                self.assertEqual(tema(texto, cid), esperado, texto)

    def test_dudas_desde_fuera_de_colombia(self):
        self.assertTrue(FUERA.search(norm("No lo puedo hacer en el extranjero no encuentro el suero")))
        self.assertFalse(FUERA.search(norm("En Cali dónde puedo conseguir el suero")))


class Balanza(unittest.TestCase):
    def test_cuenta_el_sentimiento_en_total_por_tema_y_por_contenido(self):
        items = [("antojo", "rico", "p", "a"), ("antojo", "uf", "p", "b"), ("salud", "no es fit", "x", "a"), ("otros", ".", "n", "a")]
        r = resumir(items, {"antojo": "Antojo", "salud": "Salud"}, [])
        self.assertEqual(r["balanza"], {"p": 2, "n": 1, "x": 1})
        self.assertEqual(r["por_contenido"], {"a": {"p": 1, "n": 1, "x": 1}, "b": {"p": 1, "n": 0, "x": 0}})
        self.assertEqual({t["k"]: t["balanza"] for t in r["temas"]}, {"antojo": {"p": 2, "n": 0, "x": 0}, "salud": {"p": 0, "n": 0, "x": 1}})

    def test_solo_se_aceptan_etiquetas_validas(self):
        self.assertEqual(leer_respuesta('Claro: {"0":"p","1":"z","7":"n","2":"x"}', 3), {0: "p", 2: "x"})
        self.assertEqual(leer_respuesta("sin datos", 3), {})


class MasApoyado(unittest.TestCase):
    def test_es_el_de_mas_me_gusta_que_no_sea_negativo(self):
        pz = {"titulo": "Torta", "red": "tt"}
        coms = [{"texto": "feo", "me_gusta": 90, "pieza": pz}, {"texto": "@ana rico", "me_gusta": 50, "pieza": pz}, {"texto": "ok", "me_gusta": 3, "pieza": pz}]
        r = mas_apoyado(coms, {"feo": "x", "@ana rico": "p", "ok": "n"})
        self.assertEqual(r, {"texto": "rico", "me_gusta": 50, "pieza": "Torta", "red": "tt"})


class Destacado(unittest.TestCase):
    PZ = {"titulo": "Torta", "red": "ig"}

    def caso(self, *coms):
        return [{"texto": t, "me_gusta": n, "pieza": self.PZ} for t, n in coms]

    def test_manda_la_interaccion_cuando_es_alta(self):
        r = destacado(self.caso(("me daban aguapanela", 90), ("que rico", 5)), {"me daban aguapanela": "n", "que rico": "p"})
        self.assertEqual(r["texto"], "me daban aguapanela")

    def test_con_poca_interaccion_se_elige_un_positivo_con_palabras(self):
        s = {"el ganador sale el 20": "n", "😍😍": "p", "necesito hacerla ya": "p"}
        r = destacado(self.caso(("el ganador sale el 20", 3), ("😍😍", 1), ("necesito hacerla ya", 1)), s)
        self.assertEqual(r["texto"], "necesito hacerla ya")

    def test_sin_candidatos_no_inventa(self):
        self.assertIsNone(destacado(self.caso(("feo", 9)), {"feo": "x"}))


class Unificar(unittest.TestCase):
    def test_une_las_dos_redes_y_descarta_a_los_creadores_y_los_vacios(self):
        ig = [{"postUrl": "https://www.instagram.com/p/A1/", "text": "hola", "likesCount": 2, "ownerUsername": "x"},
              {"postUrl": "https://www.instagram.com/p/A1/", "text": "gracias", "likesCount": 0, "ownerUsername": "juanfoodtime"}]
        tt = {"9": {"comentarios": [{"t": "rico", "l": 5, "c": False}, {"t": "", "l": 0, "c": False}, {"t": "yo", "l": 1, "c": True}]},
              "8": {"comentarios": [{"t": "de otra campaña", "l": 0, "c": False}]}}
        r = unificar(ig, tt, {"A1": {"red": "ig"}, "9": {"red": "tt"}})
        self.assertEqual([(c["texto"], c["me_gusta"], c["pieza"]["red"]) for c in r], [("hola", 2, "ig"), ("rico", 5, "tt")])


if __name__ == "__main__":
    unittest.main()
