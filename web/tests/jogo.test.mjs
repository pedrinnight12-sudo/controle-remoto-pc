import test from "node:test";
import assert from "node:assert/strict";
import { GestosJogo } from "../js/jogo.js";
import { logico, tamanhoLogico } from "../js/tela.js";

// Tela lógica 1000x500 (paisagem). Lado esquerdo (x < 400) = analógico.
function novo() {
  const cmds = [];
  const g = new GestosJogo({
    largura: () => 1000,
    altura: () => 500,
    enviar: (m) => cmds.push(m),
    pontoPc: (x, y) => ({ x: x / 1000, y: y / 500 }),
    sens: () => 2,
  });
  return { g, cmds };
}
const tipos = (cmds) => cmds.map((c) => c.t + (c.code ? ":" + c.code : "") + (c.button ? ":" + c.button : "") + ("down" in c ? (c.down ? "↓" : "↑") : ""));

test("toque rápido do lado direito = clique esquerdo no ponto", () => {
  const { g, cmds } = novo();
  g.down(1, 700, 250, 0);
  g.up(1, 702, 251, 120);
  assert.deepEqual(cmds, [{ t: "tap", x: 0.702, y: 251 / 500 }]);
});

test("arrastar 1 dedo do lado direito = girar câmera com botão direito", () => {
  const { g, cmds } = novo();
  g.down(1, 700, 250, 0);
  g.move(1, 720, 250, 50);
  g.move(1, 730, 240, 80);
  g.up(1, 730, 240, 100);
  assert.deepEqual(tipos(cmds), ["mouse_btn:right↓", "mouse_rel", "mouse_rel", "mouse_btn:right↑"]);
  assert.deepEqual(cmds[1], { t: "mouse_rel", dx: 40, dy: 0 });
  assert.deepEqual(cmds[2], { t: "mouse_rel", dx: 20, dy: -20 });
});

test("analógico flutuante: nasce onde o dedo toca no lado esquerdo", () => {
  const { g, cmds } = novo();
  g.down(1, 150, 300, 0);
  assert.equal(cmds.length, 0);
  assert.deepEqual(g.analogico(), { cx: 150, cy: 300, x: 150, y: 300 });
  g.move(1, 150, 220, 30); // pra cima
  assert.deepEqual(tipos(cmds), ["key:KeyW↓"]);
  g.move(1, 230, 220, 60); // diagonal ↗
  assert.deepEqual(tipos(cmds), ["key:KeyW↓", "key:KeyD↓"]);
  g.up(1, 230, 220, 90);
  assert.deepEqual(tipos(cmds).slice(2).sort(), ["key:KeyD↑", "key:KeyW↑"]);
  assert.equal(g.analogico(), null);
});

test("andar e girar a câmera ao mesmo tempo (dois polegares)", () => {
  const { g, cmds } = novo();
  g.down(1, 150, 300, 0);
  g.down(2, 700, 250, 5);
  g.move(1, 150, 220, 30);
  g.move(2, 740, 250, 40);
  assert.deepEqual(tipos(cmds), ["key:KeyW↓", "mouse_btn:right↓", "mouse_rel"]);
});

test("pinça do lado direito = roda do mouse (zoom da câmera)", () => {
  const { g, cmds } = novo();
  g.down(1, 600, 250, 0);
  g.down(2, 700, 250, 10);
  g.move(2, 790, 250, 40); // afastou 90px → 2 cliques de roda pra dentro
  assert.deepEqual(cmds, [{ t: "wheel", n: 2 }]);
  g.move(2, 700, 250, 70); // voltou 90px → 2 pra fora
  assert.deepEqual(cmds.at(-1), { t: "wheel", n: -2 });
  g.up(2, 700, 250, 80); g.up(1, 600, 250, 90);
  assert.equal(cmds.filter((c) => c.t === "tap").length, 0, "pinça não clica");
});

test("soltarTudo libera analógico e câmera", () => {
  const { g, cmds } = novo();
  g.down(1, 150, 300, 0); g.move(1, 150, 220, 10);
  g.down(2, 700, 250, 0); g.move(2, 760, 250, 10);
  g.soltarTudo();
  assert.ok(tipos(cmds).includes("key:KeyW↑") && tipos(cmds).includes("mouse_btn:right↑"));
});

test("tela girada: celular em pé vira paisagem lógica", () => {
  const janela = { innerWidth: 390, innerHeight: 844 };
  assert.deepEqual(tamanhoLogico(janela), { w: 844, h: 390, girado: true });
  // canto de cima-direita da tela física = canto de cima-esquerda lógico
  assert.deepEqual(logico(390, 0, janela), { x: 0, y: 0 });
  assert.deepEqual(logico(0, 844, janela), { x: 844, y: 390 });
  const deitado = { innerWidth: 844, innerHeight: 390 };
  assert.deepEqual(logico(10, 20, deitado), { x: 10, y: 20 });
});

test("toque rápido no lado esquerdo = clique (não fica preso no analógico)", () => {
  const { g, cmds } = novo();
  g.down(1, 150, 300, 0);
  g.move(1, 153, 302, 40); // tremidinha do dedo
  g.up(1, 153, 302, 150);
  assert.deepEqual(cmds, [{ t: "tap", x: 0.153, y: 302 / 500 }]);
});

test("segurar o analógico parado não clica", () => {
  const { g, cmds } = novo();
  g.down(1, 150, 300, 0);
  g.up(1, 150, 300, 900);
  assert.equal(cmds.length, 0);
});

test("parte de cima do lado esquerdo não vira analógico (é clique/câmera)", () => {
  const { g, cmds } = novo();
  g.down(1, 150, 100, 0);          // y=100 de 500: em cima
  assert.equal(g.analogico(), null);
  g.up(1, 150, 100, 100);
  assert.deepEqual(cmds.map((c) => c.t), ["tap"]);
});

function novoFixo() {
  const cmds = [];
  const g = new GestosJogo({
    largura: () => 1000, altura: () => 500, flutuante: () => false,
    enviar: (m) => cmds.push(m), pontoPc: (x, y) => ({ x: x / 1000, y: y / 500 }), sens: () => 2,
  });
  return { g, cmds };
}

test("analógico fixo: tocar no canto de baixo à esquerda é clique normal", () => {
  const { g, cmds } = novoFixo();
  g.down(1, 150, 400, 0);
  assert.equal(g.analogico(), null);
  g.up(1, 150, 400, 100);
  assert.deepEqual(cmds.map((c) => c.t), ["tap"]);
});

test("dois dedos subindo juntos = rolar a lista pra baixo, com o mouse em cima dela", () => {
  const { g, cmds } = novoFixo();
  g.down(1, 600, 300, 0);
  g.down(2, 700, 300, 5);
  g.move(1, 600, 270, 20); g.move(2, 700, 270, 20); // subiu 30 px
  g.move(1, 600, 240, 40); g.move(2, 700, 240, 40); // mais 30 px
  const rodas = cmds.filter((c) => c.t === "wheel").reduce((s, c) => s + c.n, 0);
  assert.ok(rodas <= -2, JSON.stringify(cmds));
  const abs = cmds.find((c) => c.t === "mouse_abs");
  assert.deepEqual(abs, { t: "mouse_abs", x: 0.65, y: 0.6 });
  assert.equal(cmds.filter((c) => c.t === "tap").length, 0);
});

test("segurar e arrastar = mouse segue o dedo (mira); soltar = clica ali", () => {
  const { g, cmds } = novoFixo();
  g.down(1, 600, 250, 0);
  g.move(1, 602, 251, 400);          // segurou parado ~0,4 s
  g.move(1, 650, 260, 450);          // agora arrasta: mouse acompanha
  g.move(1, 700, 280, 500);
  g.up(1, 700, 280, 600);
  assert.deepEqual(cmds.map((c) => c.t), ["mouse_abs", "mouse_abs", "tap"]);
  assert.deepEqual(cmds.at(-1), { t: "tap", x: 0.7, y: 280 / 500 });
  assert.ok(!cmds.some((c) => c.t === "mouse_btn"), "mira não gira câmera");
});

test("segurar parado e soltar também clica (no ponto)", () => {
  const { g, cmds } = novoFixo();
  g.down(1, 600, 250, 0);
  g.up(1, 600, 250, 800);
  assert.deepEqual(cmds, [{ t: "tap", x: 0.6, y: 0.5 }]);
});
