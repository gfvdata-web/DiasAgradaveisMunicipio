"""Do horário ao diário, por estação, no dia local (UTC-3)."""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from . import regra


def diario(horario: pd.DataFrame, inicio: date, fim: date) -> pd.DataFrame:
    """Uma linha por dia de `inicio` a `fim` (inclusive): tmax (máxima), td (média), válido.

    Dia inválido fica com tmax/td = NaN. A hora do INMET marca o fim da hora medida; o deslocamento
    de -3 h põe 03 UTC do dia D até 02 UTC do dia D+1 no dia local D.
    """
    dias = pd.date_range(inicio, fim, freq="D")
    if horario.empty:
        return pd.DataFrame({"tmax": np.nan, "td": np.nan}, index=dias)
    local = horario["utc"] + pd.Timedelta(hours=regra.FUSO_HORAS)
    g = horario.assign(dia=local.dt.normalize()).groupby("dia")
    res = pd.DataFrame({
        "tmax": g["tmax"].max(),
        "td": g["td"].mean(),
        "n_tmax": g["tmax"].count(),
        "n_td": g["td"].count(),
    }).reindex(dias)
    ok = (res["n_tmax"] >= regra.HORAS_MIN) & (res["n_td"] >= regra.HORAS_MIN)
    res.loc[~ok, ["tmax", "td"]] = np.nan
    return res[["tmax", "td"]]
