"""Monta referencia/municipios.csv: código IBGE, nome, UF, lat/lon da sede e altitude da sede.

Roda uma vez (e de novo só se o IBGE criar município). O resultado vai para o git; o pipeline
mensal não chama nenhuma destas APIs.

- Sedes: lista do IBGE organizada em github.com/kelvins/municipios-brasileiros (CSV).
- Altitude: OpenTopoData, modelo SRTM 90 m (100 pontos por chamada, 1 chamada/s).
- Malhas (docs/dados/malhas/): API de malhas do IBGE v3, qualidade mínima, 3 casas decimais
  (mesmo formato compacto do repo LeiResponsabilidadeGerencial: {"f": [{"c", "t", "g"}]}).

Uso: python -m pipeline.referencia
"""
from __future__ import annotations

import csv
import json
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONTE_SEDES = "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/municipios.csv"
API_ALTITUDE = "https://api.opentopodata.org/v1/srtm90m?locations="
API_MALHAS = "https://servicodados.ibge.gov.br/api/v3/malhas"

UFS = {
    11: "RO", 12: "AC", 13: "AM", 14: "RR", 15: "PA", 16: "AP", 17: "TO",
    21: "MA", 22: "PI", 23: "CE", 24: "RN", 25: "PB", 26: "PE", 27: "AL",
    28: "SE", 29: "BA", 31: "MG", 32: "ES", 33: "RJ", 35: "SP", 41: "PR",
    42: "SC", 43: "RS", 50: "MS", 51: "MT", 52: "GO", 53: "DF",
}


def _get(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "dias-agradaveis/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def altitudes(pontos: list[tuple[float, float]]) -> list[float]:
    saida: list[float] = []
    for i in range(0, len(pontos), 100):
        lote = pontos[i : i + 100]
        locs = "|".join(f"{lat:.4f},{lon:.4f}" for lat, lon in lote)
        for tentativa in range(5):
            try:
                dados = json.loads(_get(API_ALTITUDE + locs))
                break
            except Exception:  # noqa: BLE001 - limite de taxa: espera e tenta de novo
                time.sleep(3 + 3 * tentativa)
        else:
            raise RuntimeError(f"OpenTopoData falhou no lote {i}")
        saida += [r["elevation"] if r["elevation"] is not None else 0.0 for r in dados["results"]]
        time.sleep(1.1)
    return saida


def main() -> None:
    linhas = list(csv.DictReader(_get(FONTE_SEDES).decode("utf-8").splitlines()))
    pontos = [(float(l["latitude"]), float(l["longitude"])) for l in linhas]
    alts = altitudes(pontos)
    destino = RAIZ / "referencia" / "municipios.csv"
    with destino.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ibge", "nome", "uf", "lat", "lon", "alt", "capital"])
        for l, a in sorted(zip(linhas, alts), key=lambda x: int(x[0]["codigo_ibge"])):
            w.writerow([l["codigo_ibge"], l["nome"], UFS[int(l["codigo_uf"])], l["latitude"],
                        l["longitude"], round(a), l["capital"]])
    print(f"{len(linhas)} municípios gravados em {destino}")


if __name__ == "__main__":
    main()
