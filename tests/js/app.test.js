// Funções puras do app.js num contexto sem DOM (window.__TESTE__ impede a carga).
const { test } = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const codigo = fs.readFileSync(path.join(__dirname, "../../docs/js/app.js"), "utf8");
const ctx = { window: { __TESTE__: true }, document: {}, console };
vm.createContext(ctx);
vm.runInContext(codigo + "\n;globalThis.__t = { escapar, corDoValor, hexRgb, estado, teto, diasPorMes };", ctx);
const t = ctx.__t;

test("escapar troca os 5 caracteres", () => {
  assert.strictEqual(t.escapar(`<a href="x">&'`), "&lt;a href=&quot;x&quot;&gt;&amp;&#39;");
  assert.strictEqual(t.escapar(null), "");
});

test("escala vai até 300 no ano cheio e encolhe no parcial", () => {
  t.estado.meta = { anos: { 2025: { dias: 365, fim: "2025-12-31" }, 2026: { dias: 304, fim: "2026-10-31" } } };
  t.estado.ano = 2025;
  assert.strictEqual(t.teto(), 300);
  t.estado.ano = 2026;
  assert.strictEqual(t.teto(), 250);
});

test("cor: nulo = sem dado; 0 e teto nas pontas da rampa", () => {
  t.estado.ano = 2025;
  const r = [t.hexRgb("#000000"), t.hexRgb("#ffffff"), "cinza"];
  assert.strictEqual(t.corDoValor(null, r), "cinza");
  assert.strictEqual(t.corDoValor(0, r), "rgb(0,0,0)");
  assert.strictEqual(t.corDoValor(400, r), "rgb(255,255,255)");
});

test("dias por mês respeitam a data de corte", () => {
  t.estado.ano = 2026;
  const d = t.diasPorMes();
  assert.strictEqual(d[0], 31);
  assert.strictEqual(d[9], 31);
  assert.strictEqual(d[10], 0);
  assert.strictEqual(d.reduce((a, b) => a + b, 0), 304);
});
