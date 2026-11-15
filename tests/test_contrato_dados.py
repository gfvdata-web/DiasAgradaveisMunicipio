"""Contrato dos arquivos publicados em docs/dados/ (o que o app.js espera)."""
import csv
import json
import unittest
from pathlib import Path

DADOS = Path(__file__).resolve().parent.parent / "docs" / "dados"
UFS = {"AC","AL","AM","AP","BA","CE","DF","ES","GO","MA","MG","MS","MT","PA","PB","PE","PI","PR","RJ","RN","RO","RR","RS","SC","SE","SP","TO"}


def ler(nome):
    return json.loads((DADOS / nome).read_text(encoding="utf-8"))


class Contrato(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = ler("meta.json")
        cls.ref = ler("municipios.json")
        cls.anos = sorted(cls.meta["anos"])

    def test_meta(self):
        self.assertIn("2025", self.meta["anos"])
        for a, m in self.meta["anos"].items():
            self.assertTrue(m["inicio"].startswith(a))
            self.assertGreater(m["estacoes_serie"], 150)
            self.assertLess(m["validacao"]["erro_medio_abs_dias_ano"], 30)
            self.assertEqual(m["parcial"], m["dias"] < 365)
        self.assertEqual(self.meta["regra"]["TD_MAX"], 16.0)

    def test_referencia(self):
        self.assertGreaterEqual(len(self.ref), 5570)
        self.assertEqual({v[1] for v in self.ref.values()}, UFS)

    def test_municipios_por_ano(self):
        for a in self.anos:
            d = ler(f"municipios-{a}.json")
            dias = self.meta["anos"][a]["dias"]
            self.assertEqual(set(d["m"]), set(self.ref))
            for v in d["m"].values():
                self.assertEqual(len(v), 5)
                self.assertLessEqual(v[0], v[1])
                self.assertLessEqual(v[1], dias)
                self.assertEqual(len(v[4]), 12)
                self.assertEqual(sum(v[4]), v[0])
            sem = sum(1 for v in d["m"].values() if v[1] == 0)
            self.assertLess(sem, 200)

    def test_estados_e_estacoes(self):
        for a in self.anos:
            u = ler(f"estados-{a}.json")["u"]
            self.assertLessEqual(set(u), UFS)
            for x in u.values():
                self.assertIn(str(x["max"][0]), self.ref)
            e = ler(f"estacoes-{a}.json")
            self.assertEqual(len(e["colunas"]), 11)
            for linha in e["e"]:
                self.assertEqual(len(linha), 11)
                self.assertIn(str(linha[6]), self.ref)

    def test_cidades_de_referencia(self):
        refs = {r["ibge"]: r for r in ler("municipios-2025.json")["meta"]["referencias"]}
        self.assertEqual(refs[1302603]["municipio"][0], 0)  # Manaus
        self.assertEqual(refs[2927408]["municipio"][0], 0)  # Salvador
        mv = refs[3110509]["estacoes"][0]
        self.assertEqual(mv[0], "A509")
        self.assertGreater(mv[2], 250)  # Monte Verde, estação

    def test_csv(self):
        with (DADOS / "dias-agradaveis-municipios.csv").open(encoding="utf-8") as f:
            linhas = list(csv.DictReader(f))
        self.assertEqual(len(linhas), len(self.ref) * len(self.anos))
        self.assertIn("dias_agradaveis", linhas[0])


if __name__ == "__main__":
    unittest.main()
