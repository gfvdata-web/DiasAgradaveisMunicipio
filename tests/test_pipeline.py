"""Pipeline sem rede: leitura do CSV do INMET, dia local, regra, interpolação, ponto no polígono."""
import json
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

import numpy as np

from pipeline import geo, regra
from pipeline.diario import diario
from pipeline.interpolar import distancias, estimar
from pipeline.ler_inmet import data_de_corte, ler_csv, ler_zip

FIX = Path(__file__).parent / "fixtures"


class Leitura(unittest.TestCase):
    def setUp(self):
        self.est, self.h = ler_csv((FIX / "inmet_mini.CSV").read_bytes())

    def test_cabecalho(self):
        self.assertEqual(self.est.codigo, "Z999")
        self.assertEqual(self.est.uf, "MG")
        self.assertAlmostEqual(self.est.alt, 1500.5)
        self.assertAlmostEqual(self.est.lat, -22.5)

    def test_falha_vira_nan(self):
        self.assertEqual(len(self.h), 49)
        self.assertEqual(int(self.h["td"].isna().sum()), 1 + 7)  # um -9999 e 7 vazios
        self.assertFalse((self.h["td"] < -100).any())

    def test_altitude_null(self):
        txt = (FIX / "inmet_mini.CSV").read_bytes().replace(b"ALTITUDE:;1500,5", b"ALTITUDE:;NULL")
        est, _ = ler_csv(txt)
        self.assertTrue(np.isnan(est.alt))

    def test_zip_e_corte(self):
        with tempfile.TemporaryDirectory() as d:
            z = Path(d) / "2026.zip"
            with zipfile.ZipFile(z, "w") as zf:
                zf.write(FIX / "inmet_mini.CSV", "INMET_SE_MG_Z999_TESTE_01-01-2026_A_31-10-2026.CSV")
            self.assertEqual(len(list(ler_zip(z))), 1)
            self.assertEqual(data_de_corte(["X_01-01-2026_A_31-10-2026.CSV", "Y_01-01-2026_A_15-09-2026.CSV"]),
                             date(2026, 10, 31))


class Diario(unittest.TestCase):
    def test_dia_local_e_horas_minimas(self):
        _, h = ler_csv((FIX / "inmet_mini.CSV").read_bytes())
        d = diario(h, date(2025, 1, 1), date(2025, 1, 2))
        # dia 1: a hora 02 UTC (35 °C) é do dia 31/12 local e fica fora; máxima 25,5
        self.assertAlmostEqual(d["tmax"].iloc[0], 25.5)
        self.assertAlmostEqual(d["td"].iloc[0], 12.0)
        # dia 2: só 17 horas de orvalho -> inválido
        self.assertTrue(np.isnan(d["tmax"].iloc[1]))
        self.assertTrue(np.isnan(d["td"].iloc[1]))


class Regra(unittest.TestCase):
    def test_bordas(self):
        self.assertTrue(regra.agradavel(18.0, 16.0))
        self.assertTrue(regra.agradavel(28.0, 10.0))
        self.assertFalse(regra.agradavel(17.9, 10.0))
        self.assertFalse(regra.agradavel(28.1, 10.0))
        self.assertFalse(regra.agradavel(22.0, 16.1))
        self.assertFalse(bool(regra.agradavel(np.nan, 10.0)))


class Interpolacao(unittest.TestCase):
    def test_estacao_na_sede_domina(self):
        lat = np.array([-22.0, -23.0]); lon = np.array([-46.0, -46.0]); alt = np.array([800.0, 800.0])
        dist = distancias(np.array([-22.0]), np.array([-46.0]), lat, lon)
        tx, td, dmin, n = estimar(dist, np.array([800.0]), alt, np.array([[20.0, 30.0]]), np.array([[10.0, 20.0]]))
        self.assertAlmostEqual(tx[0, 0], 20.0, delta=0.01)
        self.assertEqual(n[0, 0], 2)
        self.assertAlmostEqual(dmin[0, 0], 0.0, delta=0.01)

    def test_altitude(self):
        dist = np.array([[10.0]])
        tx, td, _, _ = estimar(dist, np.array([1000.0]), np.array([0.0]), np.array([[30.0]]), np.array([[20.0]]))
        self.assertAlmostEqual(tx[0, 0], 30.0 - 10 * regra.GRAD_TMAX)
        self.assertAlmostEqual(td[0, 0], 20.0 - 10 * regra.GRAD_TD)

    def test_fora_do_raio_e_dia_invalido(self):
        dist = np.array([[regra.RAIO_KM + 1, 50.0]])
        tmax = np.array([[25.0, np.nan], [25.0, 22.0]])
        td = np.array([[10.0, 10.0], [10.0, 12.0]])
        tx, tdp, _, n = estimar(dist, np.array([0.0]), np.array([0.0, 0.0]), tmax, td)
        self.assertTrue(np.isnan(tx[0, 0]))  # única válida no dia 0 está fora do raio
        self.assertEqual(n[0, 0], 0)
        self.assertAlmostEqual(tx[1, 0], 22.0)

    def test_distancia(self):
        d = distancias(np.array([0.0]), np.array([0.0]), np.array([0.0]), np.array([1.0]))
        self.assertAlmostEqual(d[0, 0], 111.19, delta=0.1)


class Geo(unittest.TestCase):
    def test_ponto_no_poligono(self):
        with tempfile.TemporaryDirectory() as d:
            quadrado = [[[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]], [[0.5, 0.5], [1, 0.5], [1, 1], [0.5, 1], [0.5, 0.5]]]
            Path(d, "XX.json").write_text(json.dumps({"f": [{"c": 1, "t": "P", "g": quadrado}]}))
            self.assertEqual(geo.municipio_de(1.5, 1.5, "XX", Path(d)), 1)
            self.assertIsNone(geo.municipio_de(0.7, 0.7, "XX", Path(d)))  # no buraco
            self.assertIsNone(geo.municipio_de(3, 3, "XX", Path(d)))


if __name__ == "__main__":
    unittest.main()
