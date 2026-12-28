"""Clasificación de comentarios de los informes de cierre: casos reales de Instagram y TikTok."""
import unittest

from scripts.analizar_cierre import FUERA, norm, tema, unificar


class Temas(unittest.TestCase):
    CASOS = {
        "klarens-2026": [("Estoy en México. Por cuál se reemplaza el suero costeño?", "duda_producto"),
                         ("En serio creen que eso es suero costeño? JAJAJAJAJA", "critica"), ("es mejor el de alqueria", "critica"),
                         ("El suero Klarens es el tapón del frasco🤤🤤", "marca"), ("exceso de sodio...", "salud"),
                         ("que le pasó al tenedor?", "humor"), ("La hice!!! 🙌 es deliciosa", "cocino"), ("@", "otros")],
        "ilko-2026": [("porfavor donde comprar los sartenes", "compra"), ("como se llama el sartén?", "compra"),
                      ("DONDE CONSIGO LOS ZARTENES GRACIAS", "compra"), ("de dónde es la mezcla", "receta"),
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
