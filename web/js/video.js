// Desenha o vídeo do PC no canvas: H.264 via WebCodecs, ou fotos JPEG (plano C).
export const temWebCodecs = () => typeof window.VideoDecoder === "function";

export class Video {
  constructor(canvas, aoPrecisarJpeg) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d", { alpha: false, desynchronized: true });
    this.dec = null;
    this.codec = null;
    this.esperaChave = true;
    this.aoPrecisarJpeg = aoPrecisarJpeg;
    this.largura = 0;
    this.altura = 0;
    this.aoPrimeiroQuadro = null;
    this.bytes = 0;
  }

  async configurar(cfg) {
    this.fechar();
    if (cfg.jpeg) { this.codec = null; return; }
    this.codec = cfg.codec;
    const conf = { codec: cfg.codec, optimizeForLatency: true, hardwareAcceleration: "prefer-hardware" };
    try {
      const sup = await VideoDecoder.isConfigSupported(conf);
      if (!sup.supported) {
        delete conf.hardwareAcceleration;
        const sup2 = await VideoDecoder.isConfigSupported(conf);
        if (!sup2.supported) { this.aoPrecisarJpeg(); return; }
      }
    } catch { this.aoPrecisarJpeg(); return; }
    this.dec = new VideoDecoder({
      output: (f) => this._desenhar(f, f.displayWidth, f.displayHeight),
      error: () => { this.esperaChave = true; this._recriar(conf); },
    });
    this.dec.configure(conf);
    this.conf = conf;
    this.esperaChave = true;
  }

  _recriar(conf) {
    try { this.dec?.close(); } catch {}
    this.dec = new VideoDecoder({
      output: (f) => this._desenhar(f, f.displayWidth, f.displayHeight),
      error: () => { this.esperaChave = true; },
    });
    this.dec.configure(conf);
  }

  _desenhar(img, w, h) {
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.canvas.width = w; this.canvas.height = h;
    }
    this.largura = w; this.altura = h;
    this.ctx.drawImage(img, 0, 0);
    img.close?.();
    if (this.aoPrimeiroQuadro) { const f = this.aoPrimeiroQuadro; this.aoPrimeiroQuadro = null; f(); }
  }

  // dados: ArrayBuffer com 1 byte de tipo + conteúdo
  receber(buf) {
    this.bytes += buf.byteLength;
    const tipo = new Uint8Array(buf, 0, 1)[0];
    const corpo = new Uint8Array(buf, 1);
    if (tipo === 3) {
      createImageBitmap(new Blob([corpo], { type: "image/jpeg" }))
        .then((bmp) => this._desenhar(bmp, bmp.width, bmp.height)).catch(() => {});
      return;
    }
    if (!this.dec || this.dec.state !== "configured") return;
    const chave = tipo === 1;
    if (this.esperaChave && !chave) return;
    if (this.dec.decodeQueueSize > 4 && !chave) return; // celular atrasado: pula
    this.esperaChave = false;
    try {
      this.dec.decode(new EncodedVideoChunk({ type: chave ? "key" : "delta", timestamp: performance.now() * 1000, data: corpo }));
    } catch { this.esperaChave = true; }
  }

  fechar() {
    try { this.dec?.close(); } catch {}
    this.dec = null;
  }
}
