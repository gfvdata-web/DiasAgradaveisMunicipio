"""Leitura dos CSV horários das estações automáticas do INMET (dados históricos, um ZIP por ano).

Formato: 8 linhas de cabeçalho ("CHAVE:;valor"), depois uma tabela com ';', decimal ',',
latin-1. Falha aparece como campo vazio ou -9999. Data em "2025/01/31" ou "2019-01-31";
hora em "0000 UTC" ou "00:00". As colunas são achadas pelo nome, não pela posição.
"""
from __future__ import annotations

import io
import re
import unicodedata
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass
class Estacao:
    codigo: str
    nome: str
    uf: str
    lat: float
    lon: float
    alt: float


def _sem_acento(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()


def _num(s: str) -> float:
    """Número com vírgula; 'NULL' ou vazio vira NaN (há estação sem altitude no cabeçalho)."""
    try:
        return float(s.strip().replace(",", "."))
    except ValueError:
        return float("nan")


def ler_csv(conteudo: bytes) -> tuple[Estacao, pd.DataFrame]:
    """Devolve a estação e um DataFrame com colunas utc (datetime64), tmax, td (float, NaN = falha)."""
    texto = conteudo.decode("latin-1")
    linhas = texto.splitlines()
    meta = {}
    for l in linhas[:8]:
        chave, _, valor = l.partition(";")
        meta[_sem_acento(chave).rstrip(":").strip()] = valor.split(";")[0].strip()
    est = Estacao(
        codigo=meta["CODIGO (WMO)"],
        nome=meta["ESTACAO"],
        uf=meta["UF"],
        lat=_num(meta["LATITUDE"]),
        lon=_num(meta["LONGITUDE"]),
        alt=_num(meta["ALTITUDE"]),
    )
    cab = [_sem_acento(c) for c in linhas[8].split(";")]
    i_data = 0
    i_hora = 1
    i_td = next(i for i, c in enumerate(cab) if c.startswith("TEMPERATURA DO PONTO DE ORVALHO"))
    i_tmax = next(i for i, c in enumerate(cab) if c.startswith("TEMPERATURA MAXIMA NA HORA ANT"))
    df = pd.read_csv(
        io.StringIO("\n".join(linhas[9:])), sep=";", header=None, decimal=",",
        usecols=[i_data, i_hora, i_td, i_tmax], dtype=str, keep_default_na=False,
    )
    data = df[i_data].str.replace("/", "-", regex=False)
    hora = df[i_hora].str.extract(r"(\d{2}):?(\d{2})")
    utc = pd.to_datetime(data + " " + hora[0] + ":" + hora[1], format="%Y-%m-%d %H:%M", errors="coerce")

    def coluna(i):
        v = pd.to_numeric(df[i].str.replace(",", ".", regex=False), errors="coerce")
        return v.where(v > -9000)

    saida = pd.DataFrame({"utc": utc, "tmax": coluna(i_tmax), "td": coluna(i_td)})
    return est, saida.dropna(subset=["utc"])


_FIM = re.compile(r"_A_(\d{2})-(\d{2})-(\d{4})\.CSV$", re.IGNORECASE)


def data_de_corte(nomes: list[str]) -> date:
    """Último dia coberto pelo ZIP, lido do nome dos arquivos (…_A_31-10-2026.CSV)."""
    fins = [date(int(m[3]), int(m[2]), int(m[1])) for n in nomes if (m := _FIM.search(n))]
    return max(fins)


def ler_zip(caminho: Path):
    """Itera (Estacao, DataFrame) de todos os CSV do ZIP anual."""
    with zipfile.ZipFile(caminho) as z:
        for nome in sorted(z.namelist()):
            if not nome.upper().endswith(".CSV"):
                continue
            yield ler_csv(z.read(nome))


def nomes_do_zip(caminho: Path) -> list[str]:
    with zipfile.ZipFile(caminho) as z:
        return [n for n in z.namelist() if n.upper().endswith(".CSV")]


__all__ = ["Estacao", "ler_csv", "ler_zip", "data_de_corte", "nomes_do_zip", "np"]
