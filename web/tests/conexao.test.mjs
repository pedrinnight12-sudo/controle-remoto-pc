import test, { mock } from "node:test";
import assert from "node:assert/strict";

class WSFalso {
  static criados = [];
  constructor(url) { this.url = url; this.readyState = 0; this.enviados = []; this.fechado = false; WSFalso.criados.push(this); }
  send(d) { this.enviados.push(JSON.parse(d)); }
  close() { this.fechado = true; this.readyState = 3; }
  abrir() { this.readyState = 1; this.onopen?.(); }
  msg(obj) { this.onmessage?.({ data: typeof obj === "string" ? obj : JSON.stringify(obj) }); }
}
globalThis.WebSocket = WSFalso;
globalThis.window = {};
const { Conexao } = await import("../js/conexao.js");

test("conexão meio-morta (8 s sem nada) é derrubada e refeita", () => {
  mock.timers.enable({ apis: ["setInterval", "setTimeout", "Date"] });
  WSFalso.criados = [];
  const estados = [];
  const c = new Conexao({ url: "wss://x/ws", aoMensagem() {}, aoBinario() {}, aoEstado: (s) => estados.push(s) });
  c.conectar();
  const ws = WSFalso.criados[0];
  ws.abrir();
  mock.timers.tick(2000); ws.msg({ t: "pong" });
  mock.timers.tick(7000);
  assert.equal(ws.fechado, false, "engasgo curto: não derruba");
  mock.timers.tick(2000);
  assert.equal(ws.fechado, true);
  assert.ok(estados.includes("caiu"));
  mock.timers.tick(1500);
  assert.equal(WSFalso.criados.length, 2, "reconectou");
  c.fechar();
  mock.timers.reset();
});

test("cada quadro de vídeo recebido gera um ack", () => {
  WSFalso.criados = [];
  const bin = [];
  const c = new Conexao({ url: "wss://x/ws", aoMensagem() {}, aoBinario: (b) => bin.push(b), aoEstado() {} });
  c.conectar();
  const ws = WSFalso.criados[0];
  ws.abrir();
  ws.onmessage({ data: new ArrayBuffer(4) });
  assert.equal(bin.length, 1);
  assert.deepEqual(ws.enviados.at(-1), { t: "ack" });
  c.fechar();
});
