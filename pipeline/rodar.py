"""Pipeline de ponta a ponta: ZIP anual do INMET -> JSON/CSV em docs/dados/.

Uso:
    python -m pipeline.rodar                 # anos padrão (2025 e 2026), baixando o que faltar
    python -m pipeline.rodar --anos 2026     # só um ano (os outros JSON ficam como estão)
    python -m pipeline.rodar --sem-baixar    # usa os ZIP já em dados/brutos/
"""
from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.request
import warnings
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import geo, regra
from .diario import diario
from .interpolar import distancias, estimar
from .ler_inmet import data_de_corte, ler_zip, nomes_do_zip

RAIZ = Path(__file__).resolve().parent.parent
BRUTOS = RAIZ / "dados" / "brutos"
SAIDA = RAIZ / "docs" / "dados"
URL_ZIP = "https://portal.inmet.gov.br/uploads/dadoshistoricos/{ano}.zip"
ANOS_PADRAO = [2025, 2026]

# Cidades da imagem do atlas (média 2016–2025), para a tabela de conferência.
REFERENCIAS = [
    {"nome": "Monte Verde (distrito de Camanducaia, MG)", "ibge": 3110509, "estacoes": ["A509"], "atlas": "304"},
    {"nome": "Piatã (BA)", "ibge": 2924306, "estacoes": ["A430"], "atlas": "275"},
    {"nome": "São Paulo (SP)", "ibge": 3550308, "estacoes": [], "atlas": "165"},
    {"nome": "Rio de Janeiro (RJ)", "ibge": 3304557, "estacoes": [], "atlas": "35 a 42"},
    {"nome": "Manaus (AM)", "ibge": 1302603, "estacoes": [], "atlas": "0"},
    {"nome": "Salvador (BA)", "ibge": 2927408, "estacoes": [], "atlas": "0"},
]


def baixar(ano: int) -> Path:
    destino = BRUTOS / f"{ano}.zip"
    BRUTOS.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(URL_ZIP.format(ano=ano), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=600) as r, open(destino, "wb") as f:
        while bloco := r.read(1 << 20):
            f.write(bloco)
    return destino


def carregar_municipios() -> pd.DataFrame:
    return pd.read_csv(RAIZ / "referencia" / "municipios.csv", dtype={"ibge": int})


def estacoes_do_ano(zip_ano: Path, ano: int):
    """Lê o ZIP: lista de estações (dicts) e matrizes diárias tmax, td (D, S)."""
    inicio = date(ano, 1, 1)
    fim = min(data_de_corte(nomes_do_zip(zip_ano)), date(ano, 12, 31))
    ests, tmaxs, tds = [], [], []
    vistos = set()
    for est, horario in ler_zip(zip_ano):
        if any(np.isnan(v) for v in (est.lat, est.lon, est.alt)):
            print(f"  {est.codigo} {est.nome}: sem coordenada/altitude no cabeçalho, fora")
            continue
        if est.codigo in vistos:  # estação repetida em dois arquivos: junta
            i = next(j for j, e in enumerate(ests) if e["codigo"] == est.codigo)
            d = diario(horario, inicio, fim)
            tmaxs[i] = np.where(np.isnan(tmaxs[i]), d["tmax"].to_numpy(), tmaxs[i])
            tds[i] = np.where(np.isnan(tds[i]), d["td"].to_numpy(), tds[i])
            continue
        vistos.add(est.codigo)
        d = diario(horario, inicio, fim)
        ests.append({"codigo": est.codigo, "nome": est.nome.title(), "uf": est.uf,
                     "lat": est.lat, "lon": est.lon, "alt": est.alt})
        tmaxs.append(d["tmax"].to_numpy())
        tds.append(d["td"].to_numpy())
    dias = pd.date_range(inicio, fim, freq="D")
    return ests, np.array(tmaxs).T, np.array(tds).T, dias


def sede_mais_proxima(est: dict, munis: pd.DataFrame) -> int:
    """Estação na beira do mar fica fora da malha simplificada: usa a sede mais próxima da mesma UF."""
    g = munis[munis["uf"] == est["uf"]]
    d = distancias(np.array([est["lat"]]), np.array([est["lon"]]), g["lat"].to_numpy(), g["lon"].to_numpy())[0]
    return int(g["ibge"].iloc[int(np.argmin(d))])


def contar(tmax, td, meses):
    """Conta dias agradáveis por coluna: total, dias com dado e por mês (12)."""
    ok = ~np.isnan(tmax) & ~np.isnan(td)
    bom = regra.agradavel(np.nan_to_num(tmax, nan=-99), np.nan_to_num(td, nan=99)) & ok
    por_mes = np.stack([bom[meses == m].sum(axis=0) for m in range(1, 13)], axis=1)
    return bom.sum(axis=0), ok.sum(axis=0), por_mes


def leave_one_out(ests, tmax, td, serie_idx):
    """Estima cada estação com série a partir das outras e compara a contagem anual."""
    lat = np.array([e["lat"] for e in ests])
    lon = np.array([e["lon"] for e in ests])
    alt = np.array([e["alt"] for e in ests])
    dist = distancias(lat[serie_idx], lon[serie_idx], lat, lon)
    dist[np.arange(len(serie_idx)), serie_idx] = np.inf  # tira a própria estação
    tx, tdp, _, _ = estimar(dist, alt[serie_idx], alt, tmax, td)
    erros = []
    for j, s in enumerate(serie_idx):
        ok = ~np.isnan(tmax[:, s]) & ~np.isnan(td[:, s]) & ~np.isnan(tx[:, j])
        n = ok.sum()
        if n < 30:
            continue
        real = regra.agradavel(tmax[ok, s], td[ok, s]).sum()
        est = regra.agradavel(tx[ok, j], tdp[ok, j]).sum()
        erros.append((est - real) / n * 365)
    e = np.array(erros)
    return {
        "estacoes": int(len(e)),
        "erro_medio_abs_dias_ano": round(float(np.mean(np.abs(e))), 1),
        "vies_dias_ano": round(float(np.mean(e)), 1),
        "p90_erro_abs_dias_ano": round(float(np.percentile(np.abs(e), 90)), 1),
    }


def processar_ano(ano: int, munis: pd.DataFrame) -> dict:
    t0 = time.time()
    ests, tmax, td, dias = estacoes_do_ano(BRUTOS / f"{ano}.zip", ano)
    meses = dias.month.to_numpy()
    D = len(dias)

    # Estações: contagem própria e município onde ficam
    tot_e, n_e, mes_e = contar(tmax, td, meses)
    serie = n_e >= regra.COBERTURA_MIN * D
    for i, e in enumerate(ests):
        e["ibge"] = geo.municipio_de(e["lon"], e["lat"], e["uf"]) or sede_mais_proxima(e, munis)
    estacoes_json = [
        [e["codigo"], e["nome"], e["uf"], round(e["lat"], 4), round(e["lon"], 4), round(e["alt"]),
         e["ibge"], int(tot_e[i]), int(n_e[i]), bool(serie[i]), mes_e[i].astype(int).tolist()]
        for i, e in enumerate(ests)
    ]

    # Municípios: IDW diário com altitude
    lat_e = np.array([e["lat"] for e in ests])
    lon_e = np.array([e["lon"] for e in ests])
    alt_e = np.array([e["alt"] for e in ests])
    dist = distancias(munis["lat"].to_numpy(), munis["lon"].to_numpy(), lat_e, lon_e)
    tx, tdp, dmin, nus = estimar(dist, munis["alt"].to_numpy(float), alt_e, tmax, td)
    tot_m, n_m, mes_m = contar(tx, tdp, meses)
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        dmed = np.nanmedian(np.where(np.isnan(tx), np.nan, dmin), axis=0)
    nmed = np.median(nus, axis=0)
    mun_json = {}
    for i, cod in enumerate(munis["ibge"]):
        mun_json[str(cod)] = [int(tot_m[i]), int(n_m[i]),
                              None if np.isnan(dmed[i]) else round(float(dmed[i])),
                              int(nmed[i]), mes_m[i].astype(int).tolist()]

    # Estados: mediana dos municípios (ritmo anual quando o período é parcial), extremos
    ritmo = np.where(n_m > 0, tot_m / np.maximum(n_m, 1) * 365, np.nan)
    estados = {}
    for uf, g in munis.assign(r=ritmo, t=tot_m, n=n_m).groupby("uf"):
        g = g.dropna(subset=["r"])
        if g.empty:
            continue
        mx, mn = g.loc[g["r"].idxmax()], g.loc[g["r"].idxmin()]
        estados[uf] = {
            "mediana": round(float(g["t"].median())),
            "mediana_ritmo": round(float(g["r"].median())),
            "media": round(float(g["t"].mean()), 1),
            "max": [int(mx["ibge"]), int(mx["t"])],
            "min": [int(mn["ibge"]), int(mn["t"])],
            "municipios": int(len(g)),
            "estacoes": int(sum(1 for i, e in enumerate(ests) if e["uf"] == uf and serie[i])),
        }

    loo = leave_one_out(ests, tmax, td, np.flatnonzero(serie))

    refs = []
    for r in REFERENCIAS:
        m = mun_json[str(r["ibge"])]
        cods = r["estacoes"] or [e["codigo"] for e in ests if e["ibge"] == r["ibge"]]
        est_vals = [[e[0], e[1], e[7], e[8]] for e in estacoes_json if e[0] in cods]
        refs.append({"nome": r["nome"], "ibge": r["ibge"], "atlas": r["atlas"],
                     "municipio": [m[0], m[1]], "estacoes": est_vals})

    meta = {
        "ano": ano, "inicio": str(dias[0].date()), "fim": str(dias[-1].date()), "dias": D,
        "parcial": D < (366 if ano % 4 == 0 else 365),
        "estacoes_arquivo": len(ests), "estacoes_serie": int(serie.sum()),
        "validacao": loo, "referencias": refs,
    }
    SAIDA.mkdir(parents=True, exist_ok=True)
    escreve(SAIDA / f"municipios-{ano}.json", {"meta": meta, "m": mun_json})
    escreve(SAIDA / f"estacoes-{ano}.json", {"meta": meta, "colunas": [
        "codigo", "nome", "uf", "lat", "lon", "alt", "ibge", "dias", "dias_com_dado", "serie", "meses"],
        "e": estacoes_json})
    escreve(SAIDA / f"estados-{ano}.json", {"meta": meta, "u": estados})
    print(f"{ano}: {len(ests)} estações ({int(serie.sum())} com série), {D} dias, "
          f"LOO {loo}, {time.time() - t0:.0f}s")
    return meta


def escreve(caminho: Path, dados) -> None:
    caminho.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def publicar_referencia(munis: pd.DataFrame) -> None:
    escreve(SAIDA / "municipios.json", {
        str(r.ibge): [r.nome, r.uf, round(r.lat, 4), round(r.lon, 4), int(r.alt)]
        for r in munis.itertuples()})


def publicar_csv(anos: list[int], munis: pd.DataFrame) -> None:
    linhas = []
    for ano in anos:
        p = SAIDA / f"municipios-{ano}.json"
        if not p.exists():
            continue
        dados = json.loads(p.read_text(encoding="utf-8"))
        for r in munis.itertuples():
            v = dados["m"][str(r.ibge)]
            linhas.append([ano, r.ibge, r.nome, r.uf, int(r.alt), v[0], v[1], v[2], v[3], *v[4]])
    with (SAIDA / "dias-agradaveis-municipios.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ano", "ibge", "municipio", "uf", "altitude_sede_m", "dias_agradaveis",
                    "dias_com_estimativa", "dist_estacao_km", "estacoes_usadas",
                    *[f"m{m:02d}" for m in range(1, 13)]])
        w.writerows(linhas)


def publicar_meta(anos_meta: dict) -> None:
    caminho = SAIDA / "meta.json"
    atual = json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else {"anos": {}}
    for ano, m in anos_meta.items():
        atual["anos"][str(ano)] = {k: m[k] for k in ("inicio", "fim", "dias", "parcial",
                                                       "estacoes_arquivo", "estacoes_serie", "validacao")}
    atual["gerado_em"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    atual["regra"] = {k: getattr(regra, k) for k in (
        "TMAX_MIN", "TMAX_MAX", "TD_MAX", "HORAS_MIN", "COBERTURA_MIN", "VIZINHAS", "RAIO_KM",
        "POTENCIA", "GRAD_TMAX", "GRAD_TD")}
    atual["fonte"] = "INMET, dados históricos das estações automáticas (portal.inmet.gov.br/dadoshistoricos)"
    escreve(caminho, atual)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--anos", type=int, nargs="+", default=ANOS_PADRAO)
    ap.add_argument("--sem-baixar", action="store_true")
    args = ap.parse_args()
    munis = carregar_municipios()
    metas = {}
    for ano in args.anos:
        if not args.sem_baixar:
            baixar(ano)
        metas[ano] = processar_ano(ano, munis)
    publicar_referencia(munis)
    publicar_meta(metas)
    publicar_csv(sorted({*ANOS_PADRAO, *args.anos}), munis)


if __name__ == "__main__":
    main()
