import test from "node:test";
import assert from "node:assert/strict";
import { Diagnostico } from "../js/diag.js";

test("conta quadros por segundo, desenhos e a maior pausa sem receber nada", () => {
  const d = new Diagnostico();
  for (let i = 0; i < 30; i++) d.recebeu(1000 + i * 33);       // 30 quadros em ~1 s
  d.recebeu(1000 + 29 * 33 + 1500);                            // pausa de 1,5 s
  for (let i = 0; i < 20; i++) d.desenhou(1000 + i * 50);
  const r = d.resumo(1000 + 29 * 33 + 1500);
  assert.equal(r.maiorPausa, 1500);
  assert.ok(r.fps >= 5 && r.fps <= 31, String(r.fps));
  assert.equal(r.desenhados > 0, true);
});

test("rtt do ping", () => {
  const d = new Diagnostico();
  d.enviouPing(100); d.chegouPong(145);
  assert.equal(d.resumo(200).rtt, 45);
});

test("texto curto pra tela", () => {
  const d = new Diagnostico();
  d.recebeu(0); d.recebeu(500);
  assert.match(d.texto(500), /fps .* pausa .* ms/);
});
