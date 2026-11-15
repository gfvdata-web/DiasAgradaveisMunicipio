/* Mapa em Canvas dos 5.570 municípios (mesma técnica do LeiResponsabilidadeGerencial/site/mapa.js).
   Path2D em cache: recolorir o país inteiro custa um quadro. Projeção equiretangular com correção
   de cosseno em -15° de latitude: o mapa mostra onde fica cada município, não mede área.
   Malhas no formato compacto {"f":[{"c": código, "t": "P"|"MP", "g": coordenadas}]}. */
"use strict";

const Mapa = (() => {
  const LAT0 = (-15 * Math.PI) / 180;
  const st = {
    cv: null, municipais: [], ufs: null, caminhos: new Map(), caixas: new Map(), ordem: [],
    contorno: null, proj: null, largura: 0, altura: 0, pontos: [], hover: null,
  };

  function limites(cols) {
    let lo0 = 180, la0 = 90, lo1 = -180, la1 = -90;
    const ver = (c) => {
      if (typeof c[0] === "number") {
        if (c[0] < lo0) lo0 = c[0];
        if (c[0] > lo1) lo1 = c[0];
        if (c[1] < la0) la0 = c[1];
        if (c[1] > la1) la1 = c[1];
      } else for (const x of c) ver(x);
    };
    for (const col of cols) for (const f of col.f) ver(f.g);
    return [lo0, la0, lo1, la1];
  }

  function projetor([lo0, la0, lo1, la1], larg, alt, margem = 6) {
    const k = Math.cos(LAT0);
    const w = (lo1 - lo0) * k, h = la1 - la0;
    const esc = Math.min((larg - 2 * margem) / w, (alt - 2 * margem) / h);
    const dx = margem + (larg - 2 * margem - w * esc) / 2;
    const dy = margem + (alt - 2 * margem - h * esc) / 2;
    return (lon, lat) => [dx + (lon - lo0) * k * esc, dy + (la1 - lat) * esc];
  }

  function montaPath(f, proj, caixa) {
    const p = new Path2D();
    const pols = f.t === "MP" ? f.g : [f.g];
    for (const pol of pols) for (const anel of pol) {
      anel.forEach(([lon, lat], i) => {
        const [x, y] = proj(lon, lat);
        if (caixa) {
          if (x < caixa[0]) caixa[0] = x;
          if (y < caixa[1]) caixa[1] = y;
          if (x > caixa[2]) caixa[2] = x;
          if (y > caixa[3]) caixa[3] = y;
        }
        if (i === 0) p.moveTo(x, y); else p.lineTo(x, y);
      });
      p.closePath();
    }
    return p;
  }

  function dimensiona() {
    const larg = st.cv.parentElement.clientWidth - 16;
    const alt = Math.round(larg * 0.95);
    const dpr = window.devicePixelRatio || 1;
    st.cv.style.width = larg + "px";
    st.cv.style.height = alt + "px";
    st.cv.width = Math.round(larg * dpr);
    st.cv.height = Math.round(alt * dpr);
    st.largura = larg;
    st.altura = alt;
  }

  function monta() {
    dimensiona();
    st.proj = projetor(limites(st.municipais), st.largura, st.altura);
    st.caminhos.clear();
    st.caixas.clear();
    st.ordem = [];
    for (const col of st.municipais) for (const f of col.f) {
      const caixa = [Infinity, Infinity, -Infinity, -Infinity];
      st.caminhos.set(f.c, montaPath(f, st.proj, caixa));
      st.caixas.set(f.c, caixa);
      st.ordem.push(f.c);
    }
    const junto = new Path2D();
    for (const f of st.ufs.f) junto.addPath(montaPath(f, st.proj));
    st.contorno = junto;
  }

  function cor(nome) {
    return getComputedStyle(document.documentElement).getPropertyValue(nome).trim();
  }

  /* corDe(ibge) -> cor de preenchimento; pontos: [{lon, lat, cor, id}] desenhados por cima. */
  function desenha(corDe, pontos = [], selecionado = null) {
    const ctx = st.cv.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, st.largura, st.altura);
    for (const c of st.ordem) {
      ctx.fillStyle = corDe(c);
      ctx.fill(st.caminhos.get(c));
    }
    ctx.strokeStyle = cor("--contorno");
    ctx.lineWidth = 0.7;
    ctx.stroke(st.contorno);
    st.pontos = pontos.map((p) => {
      const [x, y] = st.proj(p.lon, p.lat);
      return { ...p, x, y };
    });
    const r = st.largura < 500 ? 3.2 : 4.5;
    for (const p of st.pontos) {
      ctx.beginPath();
      ctx.arc(p.x, p.y, r, 0, Math.PI * 2);
      ctx.fillStyle = p.cor;
      ctx.fill();
      ctx.lineWidth = 0.8;
      ctx.strokeStyle = cor("--contorno");
      ctx.stroke();
    }
    ctx.strokeStyle = cor("--realce");
    for (const [alvo, larg] of [[selecionado, 2.2], [st.hover, 1.4]]) {
      if (alvo && st.caminhos.get(alvo)) {
        ctx.lineWidth = larg;
        ctx.stroke(st.caminhos.get(alvo));
      }
    }
  }

  function municipioEm(x, y) {
    const ctx = st.cv.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    for (const c of st.ordem) {
      const b = st.caixas.get(c);
      if (x < b[0] || x > b[2] || y < b[1] || y > b[3]) continue;
      if (ctx.isPointInPath(st.caminhos.get(c), x * dpr, y * dpr)) return c;
    }
    return null;
  }

  function pontoEm(x, y) {
    let melhor = null, dmin = 8 * 8;
    for (const p of st.pontos) {
      const d = (p.x - x) ** 2 + (p.y - y) ** 2;
      if (d < dmin) { dmin = d; melhor = p; }
    }
    return melhor;
  }

  function iniciar(cv, municipais, ufs) {
    st.cv = cv;
    st.municipais = municipais;
    st.ufs = ufs;
    monta();
  }

  return {
    iniciar, desenha, municipioEm, pontoEm,
    redimensiona: monta,
    set hover(v) { st.hover = v; },
    get hover() { return st.hover; },
  };
})();
