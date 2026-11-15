# Dias de clima agradável por município

https://climaagradavel.gfvdata.com/

Quantos dias por ano cada município brasileiro tem **máxima entre 18 °C e 28 °C sem abafar** (ponto de orvalho médio até 16 °C). A conta usa os dados horários das estações automáticas do [INMET](https://portal.inmet.gov.br/dadoshistoricos), dia a dia, e estima o valor da sede de cada município pelas estações vizinhas, com correção de altitude. Anos: 2025 (completo) e 2026 (até o último mês publicado pelo INMET).

## Como rodar
```bash
pip install -r requirements.txt
python -m pipeline.rodar          # baixa os ZIP do INMET e gera docs/dados/
bash scripts/check                # testes, sem rede
python -m http.server 8791 --directory docs
```

## Estrutura
- `pipeline/`: leitura do INMET, dia local, regra, interpolação e publicação.
- `referencia/municipios.csv`: sedes municipais (IBGE) com altitude (SRTM, OpenTopoData).
- `docs/`: página estática e `dados/` (JSON e CSV gerados; malhas do IBGE).
- `tests/`: testes do pipeline, do contrato dos dados e da página.

## Método e cuidados
Estão na própria página, na seção "Como a conta é feita". Resumo: dia válido com ≥ 18 horas de dado; IDW com até 8 estações em 300 km, peso 1/d², máxima −0,65 °C e orvalho −0,2 °C a cada 100 m de altitude; validação deixando cada estação de fora.

Fontes: INMET (dados meteorológicos), IBGE (malha municipal e sedes), SRTM via OpenTopoData (altitude).
