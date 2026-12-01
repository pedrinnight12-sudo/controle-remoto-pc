// Diagnóstico na tela: quantos quadros chegam e são desenhados, maior pausa da rede e atraso (ping).
const JANELA_MS = 5000;

export const VERSAO = "v30.11-c"; // muda a cada app novo: confirma qual versão está instalada

export class Diagnostico {
  constructor() {
    this.chegadas = [];
    this.desenhos = [];
    this.pausas = []; // [t, duração]
    this.ultimo = null;
    this.pingEm = null;
    this.rtt = null;
  }

  _limpar(lista, agora) {
    while (lista.length && agora - (Array.isArray(lista[0]) ? lista[0][0] : lista[0]) > JANELA_MS) lista.shift();
  }

  recebeu(agora) {
    if (this.ultimo !== null) this.pausas.push([agora, agora - this.ultimo]);
    this.ultimo = agora;
    this.chegadas.push(agora);
  }

  desenhou(agora) { this.desenhos.push(agora); }
  enviouPing(agora) { this.pingEm = agora; }
  chegouPong(agora) { if (this.pingEm !== null) this.rtt = Math.round(agora - this.pingEm); }

  resumo(agora) {
    for (const l of [this.chegadas, this.desenhos, this.pausas]) this._limpar(l, agora);
    const seg = JANELA_MS / 1000;
    return {
      fps: Math.round(this.chegadas.length / seg),
      desenhados: Math.round(this.desenhos.length / seg),
      maiorPausa: Math.round(Math.max(0, ...this.pausas.map((p) => p[1]))),
      rtt: this.rtt,
    };
  }

  texto(agora) {
    const r = this.resumo(agora);
    return `${VERSAO} · chega ${r.fps} fps · mostra ${r.desenhados} fps · pausa ${r.maiorPausa} ms · ping ${r.rtt ?? "?"} ms`;
  }
}
