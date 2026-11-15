"""IDW diário com correção de altitude, das estações para pontos (sedes municipais ou uma estação no leave-one-out)."""
from __future__ import annotations

import numpy as np

from . import regra

RAIO_TERRA = 6371.0


def distancias(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Matriz de distâncias (km) entre os pontos 1 (linhas) e 2 (colunas), haversine."""
    la1, lo1 = np.radians(lat1)[:, None], np.radians(lon1)[:, None]
    la2, lo2 = np.radians(lat2)[None, :], np.radians(lon2)[None, :]
    a = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * RAIO_TERRA * np.arcsin(np.sqrt(a))


def estimar(dist: np.ndarray, alt_ponto: np.ndarray, alt_est: np.ndarray,
            tmax: np.ndarray, td: np.ndarray):
    """Estima tmax e td diários em cada ponto.

    dist: (P, S) km; alt_ponto: (P,); alt_est: (S,); tmax, td: (D, S) com NaN em dia inválido.
    Devolve tmax_p, td_p: (D, P) (NaN sem estação no raio), dist_min (D, P), n_usadas (D, P).
    """
    D, S = tmax.shape
    P = dist.shape[0]
    k = min(regra.VIZINHAS, S)
    # Ordem das estações por distância, uma vez só; a cada dia pegamos as k mais próximas válidas.
    ordem = np.argsort(dist, axis=1)
    dist_ord = np.take_along_axis(dist, ordem, axis=1)
    no_raio = dist_ord <= regra.RAIO_KM
    corte = int(no_raio.sum(axis=1).max()) if P else 0
    ordem, dist_ord, no_raio = ordem[:, :corte], dist_ord[:, :corte], no_raio[:, :corte]
    dalt = (alt_ponto[:, None] - alt_est[ordem]) / 100.0  # (P, corte)
    peso_base = 1.0 / np.maximum(dist_ord, regra.DIST_MIN_KM) ** regra.POTENCIA

    out_tmax = np.full((D, P), np.nan)
    out_td = np.full((D, P), np.nan)
    out_dmin = np.full((D, P), np.nan)
    out_n = np.zeros((D, P), dtype=np.int16)
    valido_est = ~np.isnan(tmax) & ~np.isnan(td)
    for d in range(D):
        v = valido_est[d][ordem] & no_raio  # (P, corte)
        # posição de cada candidato válido entre os válidos: fica só com os k primeiros
        rank = np.cumsum(v, axis=1)
        usa = v & (rank <= k)
        n = usa.sum(axis=1)
        w = np.where(usa, peso_base, 0.0)
        soma = w.sum(axis=1)
        com = soma > 0
        tx = np.nan_to_num(tmax[d][ordem]) - regra.GRAD_TMAX * dalt
        tdw = np.nan_to_num(td[d][ordem]) - regra.GRAD_TD * dalt
        with np.errstate(invalid="ignore", divide="ignore"):
            out_tmax[d] = np.where(com, (w * tx).sum(axis=1) / soma, np.nan)
            out_td[d] = np.where(com, (w * tdw).sum(axis=1) / soma, np.nan)
        primeira = np.argmax(v, axis=1)
        out_dmin[d] = np.where(com, dist_ord[np.arange(P), primeira], np.nan)
        out_n[d] = n
    return out_tmax, out_td, out_dmin, out_n
