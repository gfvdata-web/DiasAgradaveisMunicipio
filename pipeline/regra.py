"""Todos os parâmetros da conta num lugar só. Mudou aqui, mude também a seção Metodologia da página."""

# Dia agradável: máxima entre 18 e 28 °C e ponto de orvalho médio até 16 °C (mesmo critério do atlas).
TMAX_MIN = 18.0
TMAX_MAX = 28.0
TD_MAX = 16.0

# Dia válido numa estação: pelo menos 18 das 24 horas com dado nas duas variáveis.
HORAS_MIN = 18
# Estação entra na lista "estações com série" do ano: pelo menos 80% dos dias do período válidos.
COBERTURA_MIN = 0.80

# Fuso usado para o dia local: as horas do INMET vêm em UTC; o Brasil quase todo está em UTC-3.
FUSO_HORAS = -3

# Interpolação para a sede do município (IDW por dia).
VIZINHAS = 8          # no máximo 8 estações
RAIO_KM = 300.0       # só estações até 300 km
POTENCIA = 2.0        # peso 1/d²
DIST_MIN_KM = 1.0     # evita divisão por zero quando a estação está na sede
# Gradiente com a altitude, em °C por 100 m (sobe 100 m, esfria tanto).
GRAD_TMAX = 0.65
GRAD_TD = 0.20


def agradavel(tmax, td):
    """Funciona com números e com arrays numpy (NaN dá False)."""
    return (tmax >= TMAX_MIN) & (tmax <= TMAX_MAX) & (td <= TD_MAX)
