import test from "node:test";
import assert from "node:assert/strict";
import { classificarDoisDedos } from "../js/gestos.js";
import { joyParaTeclas } from "../js/joystick.js";
import { toqueParaPc } from "../js/coords.js";
import { layoutPadrao, carregarLayout, salvarLayout, exportarLayout, importarLayout } from "../js/layout.js";

const P = (x, y) => ({ x, y });

test("pinça: dedos se afastando", () => {
  assert.equal(classificarDoisDedos(P(100, 100), P(200, 100), P(80, 100), P(220, 100)), "pinca");
});
test("arrastar: dois dedos juntos para o lado", () => {
  assert.equal(classificarDoisDedos(P(100, 100), P(200, 100), P(130, 110), P(230, 110)), "arrastar");
});
test("movimento pequeno ainda não decide", () => {
  assert.equal(classificarDoisDedos(P(100, 100), P(200, 100), P(102, 101), P(202, 101)), null);
});

test("joystick diagonal ↗ = W+D", () => {
  assert.deepEqual([...joyParaTeclas(0.7, -0.7)].sort(), ["KeyD", "KeyW"]);
});
test("joystick na zona morta = nada", () => {
  assert.equal(joyParaTeclas(0.1, 0.1).size, 0);
});
test("joystick para baixo = S", () => {
  assert.deepEqual([...joyParaTeclas(0, 1)], ["KeyS"]);
});

const canvas = { left: 0, top: 0, width: 1000, height: 500 };
test("toque sem zoom com tarja lateral", () => {
  // vídeo 800x500 dentro de 1000x500 → tarja de 100px de cada lado
  assert.deepEqual(toqueParaPc(500, 250, { zoom: 1, panX: 0, panY: 0 }, canvas, 800, 500), { x: 0.5, y: 0.5 });
  assert.equal(toqueParaPc(50, 250, { zoom: 1, panX: 0, panY: 0 }, canvas, 800, 500), null);
});
test("touch→pc com zoom 2x deslocado", () => {
  // zoom 2 centrado: pan move o conteúdo; toque no centro da tela com pan (-200,0)
  const r = toqueParaPc(500, 250, { zoom: 2, panX: -200, panY: 0 }, canvas, 1000, 500);
  // conteúdo transformado: x_tela = x_base*2 + panX - 500 (origem no centro) → ver coords.js
  assert.ok(Math.abs(r.x - 0.6) < 1e-9 && Math.abs(r.y - 0.5) < 1e-9, JSON.stringify(r));
});

function memoria() {
  const m = new Map();
  return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)) };
}
test("layout inválido no storage → padrão", () => {
  const s = memoria(); s.setItem("layout", "{lixo");
  assert.deepEqual(carregarLayout(s), layoutPadrao());
});
test("layout salvo volta igual", () => {
  const s = memoria(); const l = layoutPadrao(); l.opacidade = 0.3; l.botoes[0].x = 0.42;
  salvarLayout(s, l);
  assert.deepEqual(carregarLayout(s), l);
});
test("exportar/importar", () => {
  const l = layoutPadrao(); l.opacidade = 0.5;
  assert.deepEqual(importarLayout(exportarLayout(l)), l);
  assert.equal(importarLayout("nada"), null);
});
test("layout padrão tem analógico, pulo e botões grandes", () => {
  const l = layoutPadrao();
  assert.ok(l.joystick && l.botoes.some((b) => b.acao === "key:Space"));
  assert.ok(l.botoes.every((b) => b.tam >= 0.1));
});

import { urlDoServidor } from "../js/conexao.js";
test("url: no PWA usa a própria origem", () => {
  globalThis.window = {};
  assert.equal(urlDoServidor(null, { protocol: "https:", origin: "https://pc.exemplo.ts.net" }), "wss://pc.exemplo.ts.net/ws");
});
test("url: no app usa o endereço salvo e completa https", () => {
  globalThis.window = { Capacitor: { isNativePlatform: () => true } };
  assert.equal(urlDoServidor("pc.exemplo.ts.net/", { protocol: "capacitor:", origin: "capacitor://localhost" }), "wss://pc.exemplo.ts.net/ws");
  assert.equal(urlDoServidor("", { protocol: "capacitor:", origin: "capacitor://localhost" }), null);
});

test("toque com imagem esticada (preenche a tela)", () => {
  const r = toqueParaPc(250, 125, { zoom: 1, panX: 0, panY: 0 }, { left: 0, top: 0, width: 1000, height: 500 }, 800, 600, true);
  assert.deepEqual(r, { x: 0.25, y: 0.25 });
});

test("layout antigo ganha analógico pequeno", () => {
  const s = memoria(); const velho = layoutPadrao(); velho.versao = 1; velho.joystick.tam = 0.34;
  salvarLayout(s, velho);
  const l = carregarLayout(s);
  assert.ok(l.joystick.tam <= 0.26 && l.versao >= 2);
});
