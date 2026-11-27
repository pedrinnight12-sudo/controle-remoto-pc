// WebSocket com o PC: reconecta sozinho e manda ping a cada 1 s.
export function urlDoServidor(salvo, local = window.location) {
  const ehApp = !!window.Capacitor?.isNativePlatform?.() || local.protocol === "capacitor:";
  let base = ehApp || local.protocol === "file:" ? (salvo || "") : local.origin;
  if (!base) return null;
  base = base.trim().replace(/\/+$/, "");
  if (!/^https?:\/\//i.test(base)) base = "https://" + base;
  return base.replace(/^http/i, "ws") + "/ws";
}

export class Conexao {
  constructor({ url, aoMensagem, aoBinario, aoEstado }) {
    this.url = url;
    this.aoMensagem = aoMensagem;
    this.aoBinario = aoBinario;
    this.aoEstado = aoEstado;
    this.ws = null;
    this.espera = 1000;
    this.parado = false;
    this.ping = null;
    this.timer = null;
  }

  conectar() {
    clearTimeout(this.timer);
    this.parado = false;
    if (!this.url) { this.aoEstado("sem-endereco"); return; }
    this.aoEstado("conectando");
    let ws;
    try { ws = new WebSocket(this.url); } catch { this._agendar(); return; }
    ws.binaryType = "arraybuffer";
    this.ws = ws;
    ws.onopen = () => {
      this.espera = 1000;
      this.aoEstado("ok");
      this.ping = setInterval(() => this.enviar({ t: "ping" }), 1000);
    };
    ws.onmessage = (ev) => {
      if (typeof ev.data === "string") {
        try { this.aoMensagem(JSON.parse(ev.data)); } catch {}
      } else this.aoBinario(ev.data);
    };
    ws.onclose = (ev) => {
      clearInterval(this.ping);
      if (this.ws !== ws) return;
      this.ws = null;
      if (ev.code === 4001) { this.aoEstado("substituido"); return; }
      if (ev.code === 4003) { this.aoEstado("desligado"); this._agendar(5000); return; }
      this.aoEstado("caiu");
      this._agendar();
    };
  }

  _agendar(ms) {
    if (this.parado) return;
    const t = ms ?? this.espera;
    this.espera = Math.min(this.espera * 1.6, 10000);
    this.timer = setTimeout(() => this.conectar(), t);
  }

  enviar(obj) {
    if (this.ws?.readyState === 1) this.ws.send(JSON.stringify(obj));
  }

  fechar() {
    this.parado = true;
    clearTimeout(this.timer);
    clearInterval(this.ping);
    const ws = this.ws;
    this.ws = null;
    ws?.close();
  }
}
