/* Página: só lê os JSON de dados/ (gerados por pipeline/rodar.py) e desenha.
   municipios.json      {ibge: [nome, uf, lat, lon, alt]}
   municipios-<ano>.json {meta, m: {ibge: [dias, dias_com_estimativa, dist_km, estacoes_usadas, [12 meses]]}}
   estados-<ano>.json    {meta, u: {UF: {mediana, mediana_ritmo, media, max:[ibge,dias], min, municipios, estacoes}}}
   estacoes-<ano>.json   {meta, colunas, e: [[codigo, nome, uf, lat, lon, alt, ibge, dias, dias_com_dado, serie, meses]]}
   meta.json             {anos: {<ano>: {inicio, fim, dias, parcial, estacoes_*, validacao}}, regra, gerado_em} */
"use strict";

const ANOS = [2025, 2026];
const UFS_MALHA = ["AC","AL","AM","AP","BA","CE","DF","ES","GO","MA","MG","MS","MT","PA","PB","PE","PI","PR","RJ","RN","RO","RR","RS","SC","SE","SP","TO"];
const MESES = ["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"];
const LONGE_KM = 100;

const estado = { ano: 2025, visao: "municipios", sel: null, ranking: "BR", dados: {}, ref: null, meta: null };

function escapar(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
const fmt = (n) => (n === null || n === undefined ? "—" : Number(n).toLocaleString("pt-BR"));
/* " (42% do período)": dias sobre o total de dias com dado; vazio sem total. */
const pct = (dias, total, ano = estado.ano) => (total > 0 ? ` (${Math.round((100 * dias) / total)}%${estado.meta.anos[ano].parcial ? " do período" : " do ano"})` : "");
const dataBR = (s) => s.split("-").reverse().join("/");

async function json(caminho) {
  const r = await fetch("dados/" + caminho);
  if (!r.ok) throw new Error(caminho + ": HTTP " + r.status);
  return r.json();
}

/* Cor: rampa entre --rampa-0 e --rampa-1 (lidas do CSS, mudam com o tema). Escala 0 até o teto
   do período (300 dias num ano inteiro, proporcional quando o ano é parcial); acima disso satura. */
function hexRgb(h) {
  const m = h.replace("#", "");
  return [0, 2, 4].map((i) => parseInt(m.slice(i, i + 2), 16));
}
function rampa() {
  const css = getComputedStyle(document.documentElement);
  return [hexRgb(css.getPropertyValue("--rampa-0").trim()), hexRgb(css.getPropertyValue("--rampa-1").trim()), css.getPropertyValue("--sem-dado").trim()];
}
function teto() {
  const m = estado.meta.anos[estado.ano];
  return Math.round((300 * m.dias) / 365);
}
function corDoValor(v, r) {
  if (v === null || v === undefined) return r[2];
  const t = Math.max(0, Math.min(1, v / teto()));
  const u = Math.pow(t, 0.85);
  const rgb = r[0].map((a, i) => Math.round(a + (r[1][i] - a) * u));
  return `rgb(${rgb.join(",")})`;
}

const dadosAno = () => estado.dados[estado.ano];
function valorMunicipio(ibge) {
  const v = dadosAno().mun.m[ibge];
  return v && v[1] > 0 ? v[0] : null;
}

function desenhar() {
  const r = rampa();
  const d = dadosAno();
  let corDe, pontos = [];
  if (estado.visao === "estados") {
    corDe = (c) => {
      const uf = estado.ref[c]?.[1];
      const u = uf && d.uf.u[uf];
      return corDoValor(u ? u.mediana : null, r);
    };
  } else if (estado.visao === "estacoes") {
    corDe = () => r[2];
    pontos = d.est.e.filter((e) => e[9]).map((e) => ({ id: e[0], lon: e[4], lat: e[3], cor: corDoValor(e[7], r), e }));
  } else {
    corDe = (c) => corDoValor(valorMunicipio(c), r);
  }
  Mapa.desenha(corDe, pontos, estado.sel);
  desenharLegenda(r);
}

function desenharLegenda(r) {
  const t = teto();
  const cores = [0, 0.25, 0.5, 0.75, 1].map((x) => corDoValor(x * t, r)).join(",");
  document.getElementById("legenda").innerHTML =
    `<span>0</span><span class="legenda-barra" style="background:linear-gradient(90deg,${cores})"></span><span>${t}+ dias</span>` +
    `<span><span class="legenda-chave"></span> sem estimativa</span>`;
  const m = estado.meta.anos[estado.ano];
  const nota = {
    municipios: "Cada município recebe a estimativa para a sua sede.",
    estados: "Cada estado pintado pela mediana dos seus municípios.",
    estacoes: `Só as ${fmt(m.estacoes_serie)} estações com pelo menos 80% dos dias válidos no período; a cor é a contagem da própria estação.`,
  }[estado.visao];
  document.getElementById("legenda-nota").textContent =
    nota + (m.parcial ? ` Ano parcial: de ${dataBR(m.inicio)} a ${dataBR(m.fim)} (${m.dias} dias), por isso a escala vai até ${t}.` : "");
}

function estacoesDoMunicipio(ibge) {
  return dadosAno().est.e.filter((e) => e[6] === ibge && e[8] > 0);
}

function barrasMeses(meses, diasMes) {
  const max = Math.max(...diasMes, 1);
  const barras = meses.map((v, i) => {
    const vazio = diasMes[i] === 0;
    const h = vazio ? 4 : Math.max(2, (v / max) * 100);
    return `<div class="mes${vazio ? " vazio" : ""}" style="height:${h}%" title="${MESES[i]}: ${vazio ? "sem dado" : v + " dias"}"></div>`;
  }).join("");
  return `<div class="meses" aria-hidden="true">${barras}</div><div class="meses-rotulo">${MESES.map((m) => `<span>${m[0].toUpperCase()}</span>`).join("")}</div>`;
}

function diasPorMes() {
  const m = estado.meta.anos[estado.ano];
  const fim = new Date(m.fim + "T12:00:00");
  return MESES.map((_, i) => {
    const total = new Date(estado.ano, i + 1, 0).getDate();
    if (fim.getFullYear() > estado.ano || fim.getMonth() > i) return total;
    if (fim.getMonth() === i) return fim.getDate();
    return 0;
  });
}

function painelMunicipio(ibge) {
  const ref = estado.ref[ibge];
  const v = dadosAno().mun.m[ibge];
  const m = estado.meta.anos[estado.ano];
  const el = document.getElementById("painel");
  if (!ref || !v) { el.innerHTML = '<p class="painel-vazio">Município sem dado.</p>'; return; }
  const [dias, n, dist, nEst, meses] = v;
  const ritmo = n > 0 ? Math.round((dias / n) * 365) : null;
  const outro = ANOS.filter((a) => a !== estado.ano && estado.dados[a]).map((a) => {
    const w = estado.dados[a].mun.m[ibge];
    const ma = estado.meta.anos[a];
    return w ? `<dt>${a}${ma.parcial ? " (até " + dataBR(ma.fim) + ")" : ""}</dt><dd>${fmt(w[0])} dias${pct(w[0], w[1], a)}</dd>` : "";
  }).join("");
  const ests = estacoesDoMunicipio(ibge).map((e) =>
    `<dt>Estação ${escapar(e[0])}</dt><dd>${escapar(e[1])}: ${fmt(e[7])} dias em ${fmt(e[8])} com dado (${e[8] > 0 ? Math.round((100 * e[7]) / e[8]) : 0}%)</dd>`).join("");
  const avisos = [];
  if (n === 0) avisos.push("Nenhuma estação com dado num raio de 300 km: sem estimativa.");
  else if (dist !== null && dist > LONGE_KM) avisos.push(`A estação mais próxima com dado fica a cerca de ${fmt(dist)} km: estimativa pouco confiável.`);
  if (m.parcial) avisos.push(`Ano parcial (${dataBR(m.inicio)} a ${dataBR(m.fim)}). No ritmo do período, daria cerca de ${fmt(ritmo)} dias em 12 meses.`);
  el.innerHTML = `
    <h2>${escapar(ref[0])} <span class="uf">${escapar(ref[1])}</span></h2>
    <p class="numero">${n === 0 ? "—" : fmt(dias)} <small>dias agradáveis em ${estado.ano}${m.parcial ? " (até " + dataBR(m.fim) + ")" : ""}${n > 0 ? pct(dias, n) : ""}</small></p>
    ${n > 0 ? barrasMeses(meses, diasPorMes()) : ""}
    <dl>
      <dt>Altitude da sede</dt><dd>${fmt(ref[4])} m</dd>
      <dt>Dias com estimativa</dt><dd>${fmt(n)} de ${fmt(m.dias)}</dd>
      <dt>Estação mais próxima</dt><dd>${dist === null ? "—" : "~" + fmt(dist) + " km"} (${fmt(nEst)} estações na média)</dd>
      ${outro}${ests}
    </dl>
    ${avisos.map((a) => `<p class="aviso">${escapar(a)}</p>`).join("")}`;
}

function painelEstacao(e) {
  const m = estado.meta.anos[estado.ano];
  const ref = estado.ref[e[6]];
  document.getElementById("painel").innerHTML = `
    <h2>${escapar(e[1])} <span class="uf">${escapar(e[2])} · ${escapar(e[0])}</span></h2>
    <p class="numero">${fmt(e[7])} <small>dias agradáveis em ${estado.ano}, contados na estação${pct(e[7], e[8])}</small></p>
    ${barrasMeses(e[10], diasPorMes())}
    <dl>
      <dt>Altitude</dt><dd>${fmt(e[5])} m</dd>
      <dt>Dias com dado</dt><dd>${fmt(e[8])} de ${fmt(m.dias)}</dd>
      <dt>Município</dt><dd>${ref ? escapar(ref[0]) : "—"}</dd>
    </dl>`;
}

function selecionar(ibge, rolar) {
  estado.sel = ibge;
  painelMunicipio(ibge);
  desenhar();
  if (rolar && window.innerWidth <= 860) document.getElementById("painel").scrollIntoView({ behavior: "smooth", block: "start" });
}

function tabelaEstados() {
  const d = dadosAno();
  const m = estado.meta.anos[estado.ano];
  const linhas = Object.entries(d.uf.u).sort((a, b) => b[1].mediana - a[1].mediana);
  document.getElementById("desc-estados").textContent =
    `Mediana dos municípios de cada estado em ${estado.ano}${m.parcial ? " (até " + dataBR(m.fim) + ")" : ""}. Toque numa linha para ver o município com mais dias.`;
  document.getElementById("tab-estados").innerHTML =
    `<thead><tr><th>UF</th><th class="n">Mediana</th>${m.parcial ? '<th class="n">Ritmo anual</th>' : ""}<th>Município com mais dias</th><th class="n">Estações com série</th></tr></thead><tbody>` +
    linhas.map(([uf, u]) => `<tr data-ibge="${u.max[0]}"><td>${escapar(uf)}</td><td class="n">${fmt(u.mediana)}</td>${m.parcial ? `<td class="n">${fmt(u.mediana_ritmo)}</td>` : ""}<td>${escapar(estado.ref[u.max[0]]?.[0])} (${fmt(u.max[1])})</td><td class="n">${fmt(u.estacoes)}</td></tr>`).join("") +
    "</tbody>";
}

function ranking() {
  const sel = document.getElementById("sel-ranking");
  if (!sel.dataset.pronto) {
    sel.innerHTML = ["BR", ...UFS_MALHA].map((u) => `<button type="button" class="pilula" data-rk="${u}" aria-pressed="${u === "BR"}">${u === "BR" ? "Brasil" : u}</button>`).join("");
    sel.dataset.pronto = "1";
  }
  const lista = Object.entries(dadosAno().mun.m)
    .filter(([c, v]) => v[1] > 0 && (estado.ranking === "BR" || estado.ref[c]?.[1] === estado.ranking))
    .sort((a, b) => b[1][0] - a[1][0]).slice(0, 20);
  document.getElementById("ranking").innerHTML = lista.map(([c, v]) =>
    `<li><button type="button" data-ibge="${c}">${escapar(estado.ref[c][0])}</button> <span class="uf">${escapar(estado.ref[c][1])}</span> · ${fmt(v[0])} dias</li>`).join("");
}

function tabelaAtlas() {
  const refs = ANOS.filter((a) => estado.dados[a]).map((a) => [a, estado.dados[a].mun.meta.referencias]);
  const base = refs[0][1];
  const cab = refs.map(([a]) => `<th class="n">Município ${a}${estado.meta.anos[a].parcial ? "*" : ""}</th><th>Estações ${a}</th>`).join("");
  const corpo = base.map((r, i) => {
    const cols = refs.map(([, rs]) => {
      const x = rs[i];
      const est = x.estacoes.map((e) => `${escapar(e[1])}: ${e[3] === 0 ? "sem dado" : fmt(e[2])}`).join("<br>") || "—";
      return `<td class="n">${fmt(x.municipio[0])}</td><td>${est}</td>`;
    }).join("");
    return `<tr data-ibge="${r.ibge}"><td>${escapar(r.nome)}</td><td class="n">${escapar(r.atlas)}</td>${cols}</tr>`;
  }).join("");
  document.getElementById("tab-atlas").innerHTML = `<thead><tr><th>Cidade</th><th class="n">Atlas (2016–2025)</th>${cab}</tr></thead><tbody>${corpo}</tbody>`;
  const parciais = ANOS.filter((a) => estado.meta.anos[a]?.parcial).map((a) => `${a} até ${dataBR(estado.meta.anos[a].fim)}`);
  const piata = base.find((r) => r.ibge === 2924306);
  const semPiata = piata && piata.estacoes.every((e) => e[3] === 0);
  document.getElementById("nota-atlas").textContent =
    (parciais.length ? `* Ano parcial (${parciais.join(", ")}). ` : "") +
    "Monte Verde é distrito de Camanducaia: a estação A509 fica a 1.545 m, e a sede do município, a cerca de 1.000 m, por isso a estimativa municipal é menor que a da estação." +
    (semPiata ? " A estação de Piatã (A430) não tem nenhuma hora de dado nos arquivos do INMET deste período; o valor do município é estimado pelas vizinhas, que ficam mais baixas e mais quentes, e sai bem abaixo do número do atlas, que deve vir de anos em que a estação funcionava." : "");
}

function textos() {
  const m = estado.meta.anos;
  const a = ANOS.map((x) => m[x]).filter(Boolean);
  document.getElementById("fonte-linha").textContent =
    ANOS.filter((x) => m[x]).map((x) => `${x}: ${dataBR(m[x].inicio)} a ${dataBR(m[x].fim)}, ${fmt(m[x].estacoes_serie)} estações com série`).join(" · ") +
    ". Fonte: INMET, estações automáticas.";
  const m26 = m[2026];
  if (m26 && m26.parcial) document.getElementById("nota-2026").textContent = "até " + dataBR(m26.fim).slice(0, 5);
  const v = a.map((x, i) => `${ANOS[i]}: ${fmt(x.validacao.estacoes)} estações, erro médio de ${String(x.validacao.erro_medio_abs_dias_ano).replace(".", ",")} dias por ano (90% erram menos de ${String(x.validacao.p90_erro_abs_dias_ano).replace(".", ",")})`).join("; ");
  document.getElementById("txt-validacao").textContent =
    `cada estação com série foi estimada sem ela mesma, só pelas vizinhas, e a contagem comparada com a real. ${v}.`;
}

function atualizarTudo() {
  desenhar();
  tabelaEstados();
  ranking();
  if (estado.sel) painelMunicipio(estado.sel);
}

function pressionar(grupo, attr, valor) {
  for (const b of document.querySelectorAll(`#${grupo} [${attr}]`)) b.setAttribute("aria-pressed", String(b.getAttribute(attr) === String(valor)));
}

function ligarEventos() {
  const cv = document.getElementById("mapa-canvas");
  const dica = document.getElementById("mapa-dica");
  document.getElementById("sel-ano").addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-ano]");
    if (!b) return;
    estado.ano = Number(b.dataset.ano);
    pressionar("sel-ano", "data-ano", estado.ano);
    atualizarTudo();
  });
  document.getElementById("sel-visao").addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-visao]");
    if (!b) return;
    estado.visao = b.dataset.visao;
    pressionar("sel-visao", "data-visao", estado.visao);
    desenhar();
  });
  document.getElementById("sel-ranking").addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-rk]");
    if (!b) return;
    estado.ranking = b.dataset.rk;
    pressionar("sel-ranking", "data-rk", estado.ranking);
    ranking();
  });
  for (const id of ["ranking", "tab-estados", "tab-atlas"]) {
    document.getElementById(id).addEventListener("click", (ev) => {
      const alvo = ev.target.closest("[data-ibge]");
      if (alvo) {
        selecionar(Number(alvo.dataset.ibge), false);
        document.getElementById("mapa-area").scrollIntoView({ behavior: "smooth" });
      }
    });
  }
  const busca = document.getElementById("busca");
  const porNome = new Map(Object.entries(estado.ref).map(([c, r]) => [`${r[0]} - ${r[1]}`, Number(c)]));
  document.getElementById("lista-municipios").innerHTML =
    [...porNome.keys()].sort((a, b) => a.localeCompare(b, "pt-BR")).map((n) => `<option value="${escapar(n)}"></option>`).join("");
  busca.addEventListener("change", () => {
    const c = porNome.get(busca.value) ?? [...porNome.entries()].find(([n]) => n.toLowerCase().startsWith(busca.value.toLowerCase()))?.[1];
    if (c) selecionar(c, true);
  });

  const posicao = (ev) => {
    const caixa = cv.getBoundingClientRect();
    return [ev.clientX - caixa.left, ev.clientY - caixa.top];
  };
  let pendente = false;
  cv.addEventListener("mousemove", (ev) => {
    if (pendente) return;
    pendente = true;
    requestAnimationFrame(() => {
      pendente = false;
      const [x, y] = posicao(ev);
      let html = null;
      if (estado.visao === "estacoes") {
        const p = Mapa.pontoEm(x, y);
        if (p) html = `<b>${escapar(p.e[1])}</b> ${escapar(p.e[2])}<br>${fmt(p.e[7])} dias agradáveis${pct(p.e[7], p.e[8])}`;
      } else {
        const c = Mapa.municipioEm(x, y);
        if (c !== Mapa.hover) { Mapa.hover = c; desenhar(); }
        const ref = c && estado.ref[c];
        if (ref) {
          const ehUF = estado.visao === "estados";
          const val = ehUF ? dadosAno().uf.u[ref[1]]?.mediana : valorMunicipio(c);
          // denominador: dias do período (ano inteiro ou parcial); no município, os dias com estimativa
          const total = ehUF ? estado.meta.anos[estado.ano].dias : dadosAno().mun.m[c]?.[1];
          html = `<b>${escapar(ref[0])}</b> ${escapar(ref[1])}<br>${val === null || val === undefined ? "sem estimativa" : fmt(val) + " dias" + pct(val, total) + (ehUF ? ", mediana " + escapar(ref[1]) : "")}`;
        }
      }
      if (!html) { dica.hidden = true; return; }
      dica.hidden = false;
      dica.innerHTML = html;
      const larg = cv.clientWidth;
      dica.style.left = Math.min(x + 22, larg - 200) + "px";
      dica.style.top = y + 22 + "px";
    });
  });
  cv.addEventListener("mouseleave", () => {
    dica.hidden = true;
    if (Mapa.hover) { Mapa.hover = null; desenhar(); }
  });
  cv.addEventListener("click", (ev) => {
    const [x, y] = posicao(ev);
    if (estado.visao === "estacoes") {
      const p = Mapa.pontoEm(x, y);
      if (p) { painelEstacao(p.e); return; }
    }
    const c = Mapa.municipioEm(x, y);
    if (c) selecionar(c, true);
  });
  let espera;
  window.addEventListener("resize", () => {
    clearTimeout(espera);
    espera = setTimeout(() => { Mapa.redimensiona(); desenhar(); }, 150);
  });
}

function ligarTema() {
  const raiz = document.documentElement;
  const marcar = () => {
    const atual = raiz.getAttribute("data-theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    for (const b of document.querySelectorAll("#tema-switch-v2 [data-tema]")) b.setAttribute("aria-pressed", String(b.dataset.tema === atual));
  };
  document.getElementById("tema-switch-v2").addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-tema]");
    if (!b) return;
    raiz.setAttribute("data-theme", b.dataset.tema);
    try { localStorage.setItem("tema-v2", b.dataset.tema); } catch (e) { /* sem armazenamento */ }
    marcar();
    if (estado.meta) desenhar();
  });
  marcar();
}

async function iniciar() {
  ligarTema();
  try {
    const [meta, ref, ufs, ...malhas] = await Promise.all([
      json("meta.json"), json("municipios.json"), json("malhas/br-uf.json"),
      ...UFS_MALHA.map((u) => json(`malhas/${u}.json`)),
    ]);
    estado.meta = meta;
    estado.ref = ref;
    for (const a of ANOS) {
      if (!meta.anos[a]) continue;
      const [mun, uf, est] = await Promise.all([json(`municipios-${a}.json`), json(`estados-${a}.json`), json(`estacoes-${a}.json`)]);
      estado.dados[a] = { mun, uf, est };
    }
    Mapa.iniciar(document.getElementById("mapa-canvas"), malhas, ufs);
    textos();
    tabelaAtlas();
    ligarEventos();
    atualizarTudo();
  } catch (e) {
    document.getElementById("fonte-linha").textContent = "Não foi possível carregar os dados (" + e.message + ").";
  }
}

if (typeof document !== "undefined" && typeof window !== "undefined" && !window.__TESTE__) iniciar();
