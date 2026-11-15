# DiasAgradaveisMunicipio: dias de clima agradável por município (climaagradavel.gfvdata.com)

Refaz com o dado oficial do INMET o mapa "Dias por ano com clima agradável" que circulou (atlasdados.com, média 2016–2025): **máxima entre 18 e 28 °C e ponto de orvalho médio até 16 °C**, contado dia a dia nas estações automáticas e estimado para a sede de cada município, por ano (2025 completo, 2026 parcial). Investigação original: `Downloads/investigacao-clima-agradavel.md` (14/11/2026).

**Deploy:** automático no push para `main` (`.github/workflows/deploy.yml` → `wrangler deploy` do Worker de estáticos `dias-agradaveis`, secret `CLOUDFLARE_API_TOKEN` → https://climaagradavel.gfvdata.com/). O `atualizar-dados.yml` (dia 10 de cada mês) refaz 2026, commita `docs/dados/` e chama o deploy. Depois do push, conferir com `~/.claude/bin/site-check.sh`.
**Git:** commit, push e deploy só quando o dono pedir.

## Regras
- Parâmetros da conta só em `pipeline/regra.py`; mudou lá, mude a seção "Como a conta é feita" do `docs/index.html`.
- Não ajustar parâmetro para "bater" com o atlas. Divergência vira nota na página (ex.: Piatã sem dado).
- `docs/dados/` é gerado (não editar à mão), exceto `docs/dados/malhas/` (IBGE, copiado do LeiResponsabilidadeGerencial; regerar com `python -m pipeline.referencia` só se o IBGE mudar a malha).
- `referencia/municipios.csv` (sedes + altitude SRTM) é gerado uma vez por `python -m pipeline.referencia` e vai para o git: o pipeline mensal não chama IBGE nem OpenTopoData.
- Funcionalidade nova entra com teste no `scripts/check` no mesmo commit.

## Arquitetura
- `pipeline/`: `ler_inmet.py` (CSV horário do ZIP anual, colunas pelo nome), `diario.py` (dia local UTC−3, ≥ 18 horas), `regra.py`, `interpolar.py` (IDW 8 vizinhas / 300 km / 1/d², gradiente de altitude), `geo.py` (município de cada estação), `rodar.py` (orquestra, leave-one-out, grava JSON/CSV), `referencia.py`.
- `docs/`: `index.html`, `js/mapa.js` (Canvas com Path2D, técnica do LeiResponsabilidadeGerencial), `js/app.js` (só lê `dados/*.json`), `css/estilo.css` (tema `tema-v2`). Sem CDN de script.
- `wrangler.jsonc`: Worker só de assets (sem código, D1 ou Cron).
- Dados: `dados/brutos/<ano>.zip` (gitignorado, ~90 MB cada), de `https://portal.inmet.gov.br/uploads/dadoshistoricos/<ano>.zip`.

## Rodar
- `python -m pipeline.rodar` (baixa e refaz 2025 e 2026, ~2 min) · `--anos 2026` · `--sem-baixar`.
- `bash scripts/check` (sem rede); página local: `preview_start clima-local` (porta 8791).

## Achados (2026-11-14)
- 2025: 594 estações no ZIP, 271 com ≥ 80% dos dias válidos; 2026 (até 31/10): 633 e 298. O atlas diz 448 (provavelmente outro critério de falha, em 10 anos).
- Leave-one-out: erro médio ~10 dias/ano, 90% abaixo de ~26.
- Estação A509 Monte Verde: 314 dias em 2025 (atlas 304). São Paulo Mirante 179, Rio 38–44, Manaus e Salvador 0.
- Estação A430 Piatã: **nenhum dado** em 2025 e 2026; o município sai ~150 pelas vizinhas (atlas 275).
