// WebSocket com o PC: reconecta sozinho e manda ping a cada 1 s.
export function urlDoServidor(salvo, local = window.location) {
  const ehApp = !!window.Capacitor?.isNativePlatform?.() || local.protocol === "capacitor:";
  let base = ehApp || local.protocol === "file:" ? (salvo || "") : local.origin;
  if (!base) return null;
  base = base.trim().replace(/\/+$/, "");
  if (!/^https?:\/\//i.test(base)) base = "https://" + base;
  return base.replace(/^http/i, "ws") + "/ws";
}

const SILENCIO_MS = 8000; // Wi-Fi do iPhone engasga 1-3 s; só derruba se ficar mudo de verdade

export class Conexao {
  constructor({ url, aoMensagem, aoBinario, aoEstado, aoPing = () => {} }) {
    this.aoPing = aoPing;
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
      this.ultimo = Date.now();
      this.aoEstado("ok");
      this.ping = setInterval(() => {
        // celular sem sinal às vezes deixa o socket "aberto" e mudo: derruba e refaz
        if (Date.now() - this.ultimo > SILENCIO_MS) { this._caiu(ws); return; }
        this.aoPing();
        this.enviar({ t: "ping" });
      }, 1000);
    };
    ws.onmessage = (ev) => {
      this.ultimo = Date.now();
      if (typeof ev.data === "string") {
        try { this.aoMensagem(JSON.parse(ev.data)); } catch {}
      } else {
        this.enviar({ t: "ack" });
        this.aoBinario(ev.data);
      }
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

  _caiu(ws) {
    clearInterval(this.ping);
    if (this.ws === ws) this.ws = null;
    try { ws.close(); } catch {}
    this.aoEstado("caiu");
    this._agendar();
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
