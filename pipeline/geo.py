"""Ponto-no-polígono nas malhas compactas do IBGE (docs/dados/malhas/<UF>.json), para saber o município de cada estação."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MALHAS = RAIZ / "docs" / "dados" / "malhas"


def _no_anel(x: float, y: float, anel) -> bool:
    dentro = False
    n = len(anel)
    j = n - 1
    for i in range(n):
        xi, yi = anel[i]
        xj, yj = anel[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def no_poligono(lon: float, lat: float, feicao: dict) -> bool:
    poligonos = feicao["g"] if feicao["t"] == "MP" else [feicao["g"]]
    for pol in poligonos:
        if _no_anel(lon, lat, pol[0]) and not any(_no_anel(lon, lat, b) for b in pol[1:]):
            return True
    return False


@lru_cache(maxsize=None)
def _malha(uf: str, pasta: str) -> list:
    return json.loads((Path(pasta) / f"{uf}.json").read_text(encoding="utf-8"))["f"]


def municipio_de(lon: float, lat: float, uf: str, pasta: Path = MALHAS) -> int | None:
    try:
        feicoes = _malha(uf, str(pasta))
    except FileNotFoundError:
        return None
    for f in feicoes:
        if no_poligono(lon, lat, f):
            return f["c"]
    return None
