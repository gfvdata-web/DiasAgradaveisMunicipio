"""Página e publicação: ids do JS existem no HTML, links locais, GoatCounter, Worker de estáticos, workflows."""
import json
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"


class Pagina(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (DOCS / "index.html").read_text(encoding="utf-8")
        cls.js = (DOCS / "js" / "app.js").read_text(encoding="utf-8")

    def test_ids_do_js(self):
        ids = set(re.findall(r'getElementById\("([^"]+)"\)', self.js))
        ids |= set(re.findall(r'querySelectorAll\(`#([a-z-]+)', self.js))
        for i in ids:
            self.assertIn(f'id="{i}"', self.html, i)

    def test_links_locais(self):
        for alvo in re.findall(r'(?:href|src)="([^"#:]+)"', self.html):
            if alvo.startswith("//"):
                continue
            self.assertTrue((DOCS / alvo).exists(), alvo)

    def test_goatcounter_e_tema(self):
        self.assertIn('"/DiasAgradaveisMunicipio" + p', self.html)
        self.assertIn('localStorage.getItem("tema-v2")', self.html)
        self.assertIn('id="tema-switch-v2"', self.html)

    def test_sem_cdn_sem_versao(self):
        for src in re.findall(r'<script[^>]+src="(https?://[^"]+)"', self.html):
            self.assertRegex(src, r"@\d+\.\d+\.\d+|/\d+\.\d+\.\d+/", src)

    def test_malhas(self):
        ufs = re.search(r"UFS_MALHA = \[([^\]]+)\]", self.js).group(1)
        for uf in re.findall(r'"([A-Z]{2})"', ufs):
            self.assertTrue((DOCS / "dados" / "malhas" / f"{uf}.json").exists(), uf)
        self.assertTrue((DOCS / "dados" / "malhas" / "br-uf.json").exists())


class Publicacao(unittest.TestCase):
    def test_wrangler(self):
        txt = re.sub(r"^\s*//.*$", "", (RAIZ / "wrangler.jsonc").read_text(encoding="utf-8"), flags=re.M)
        w = json.loads(txt)
        self.assertEqual(w["assets"]["directory"], "./docs")
        self.assertNotIn("main", w)
        self.assertEqual(w["routes"][0]["pattern"], "climaagradavel.gfvdata.com")
        self.assertFalse(w["workers_dev"])

    def test_workflows(self):
        dep = (RAIZ / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
        self.assertIn("wrangler@4.150.0", dep)
        self.assertIn("workflow_call", dep)
        atu = (RAIZ / ".github" / "workflows" / "atualizar-dados.yml").read_text(encoding="utf-8")
        self.assertIn("cron:", atu)
        self.assertIn("python -m pipeline.rodar", atu)
        self.assertIn("uses: ./.github/workflows/deploy.yml", atu)
        self.assertIn("bash scripts/check", atu)

    def test_brutos_fora_do_git(self):
        self.assertIn("dados/brutos/*", (RAIZ / ".gitignore").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
