// Modo Jogo: igual Roblox no celular.
//  - lado esquerdo: analógico flutuante (nasce onde o polegar encosta) → W A S D
//  - lado direito: arrastar = girar câmera (botão direito + mouse), toque rápido = clique
//  - pinça no lado direito = roda do mouse (zoom da câmera)
import { joyParaTeclas } from "./joystick.js";
import { classificarDoisDedos } from "./gestos.js";

const RAIO = 70;          // px lógicos até o analógico "bater no fim"
const MOVEU = 10;         // px para virar arrasto
const TOQUE_MS = 300;     // toque rápido = clique
const MIRA_MS = 350;      // segurou parado esse tempo e arrastou = mouse segue o dedo
const PASSO_RODA = 40;    // px de pinça por clique da roda
const PASSO_ROLAR = 25;   // px de arrasto com 2 dedos por clique da roda (rolar listas)
const LADO_ESQ = 0.4;     // fração da tela que é do analógico
const TOPO_LIVRE = 0.35;  // parte de cima do lado esquerdo continua sendo clique

export class GestosJogo {
  constructor({ largura, altura = () => Infinity, flutuante = () => true, enviar, pontoPc, sens }) {
    this.flutuante = flutuante;
    this.altura = altura;
    this.largura = largura; this.enviar = enviar; this.pontoPc = pontoPc; this.sens = sens;
    this.dedos = new Map(); // id -> {papel, ...}
    this.teclas = new Set();
  }

  _teclasNovas(novas) {
    for (const k of this.teclas) if (!novas.has(k)) this.enviar({ t: "key", code: k, down: false });
    for (const k of novas) if (!this.teclas.has(k)) this.enviar({ t: "key", code: k, down: true });
    this.teclas = novas;
  }

  _papel(p) { return [...this.dedos.values()].find((d) => d.papel === p); }

  down(id, x, y, t) {
    // analógico só no canto de baixo à esquerda (igual Roblox mobile); em cima é clique/câmera
    if (this.flutuante() && !this._papel("joy") && x < this.largura() * LADO_ESQ && y > this.altura() * TOPO_LIVRE) {
      this.dedos.set(id, { papel: "joy", cx: x, cy: y, x, y, t0: t, andou: false });
      return;
    }
    const outro = [...this.dedos.entries()].find(([, d]) => d.papel === "toque" || d.papel === "cam");
    if (outro) {
      const [oid, od] = outro;
      if (od.papel === "cam") this.enviar({ t: "mouse_btn", button: "right", down: false });
      const d0 = Math.hypot(x - od.x, y - od.y);
      const par = { ids: [oid, id], ref: d0, tipo: null, a0: { x: od.x, y: od.y }, b0: { x, y } };
      this.dedos.set(oid, { papel: "pinca", x: od.x, y: od.y, par });
      this.dedos.set(id, { papel: "pinca", x, y, par });
      return;
    }
    this.dedos.set(id, { papel: "toque", x0: x, y0: y, t0: t, x, y });
  }

  move(id, x, y, t = 0) {
    const d = this.dedos.get(id);
    if (!d) return;
    if (d.papel === "joy") {
      d.x = x; d.y = y;
      let dx = (x - d.cx) / RAIO, dy = (y - d.cy) / RAIO;
      const m = Math.hypot(dx, dy);
      if (m > 1) { dx /= m; dy /= m; }
      const teclas = joyParaTeclas(dx, dy);
      if (teclas.size) d.andou = true;
      this._teclasNovas(teclas);
    } else if (d.papel === "toque") {
      if (Math.hypot(x - d.x0, y - d.y0) > MOVEU) {
        if (t - d.t0 >= MIRA_MS) {
          // segurou e arrastou: o mouse acompanha o dedo (posicionar unidade, mirar)
          d.papel = "mira";
          this._mira(d, x, y);
        } else {
          d.papel = "cam";
          this.enviar({ t: "mouse_btn", button: "right", down: true });
          this._camera(d, x, y, d.x0, d.y0);
        }
      }
    } else if (d.papel === "mira") {
      this._mira(d, x, y);
    } else if (d.papel === "cam") {
      this._camera(d, x, y, d.x, d.y);
    } else if (d.papel === "pinca") {
      d.x = x; d.y = y;
      const [a, b] = d.par.ids.map((i) => this.dedos.get(i));
      if (!a || !b) return;
      const par = d.par;
      if (!par.tipo) {
        par.tipo = classificarDoisDedos(par.a0, par.b0, a, b);
        if (!par.tipo) return;
        if (par.tipo === "arrastar") {
          // rolar: põe o mouse em cima do que vai rolar (meio dos dedos)
          const mx = (par.a0.x + par.b0.x) / 2, my = (par.a0.y + par.b0.y) / 2;
          const p = this.pontoPc(mx, my);
          if (p) this.enviar({ t: "mouse_abs", ...p });
          par.refY = my;
        }
      }
      if (par.tipo === "pinca") {
        const dist = Math.hypot(a.x - b.x, a.y - b.y);
        const passos = Math.trunc((dist - par.ref) / PASSO_RODA);
        if (passos) { this.enviar({ t: "wheel", n: passos }); par.ref += passos * PASSO_RODA; }
      } else {
        const my = (a.y + b.y) / 2;
        const passos = Math.trunc((my - par.refY) / PASSO_ROLAR); // dedos sobem → rola pra baixo
        if (passos) { this.enviar({ t: "wheel", n: passos }); par.refY += passos * PASSO_ROLAR; }
      }
    }
  }

  _mira(d, x, y) {
    d.x = x; d.y = y;
    const p = this.pontoPc(x, y);
    if (p) this.enviar({ t: "mouse_abs", ...p });
  }

  _tap(x, y) {
    const p = this.pontoPc(x, y);
    if (p) this.enviar({ t: "tap", ...p });
  }

  _camera(d, x, y, ax, ay) {
    const dx = Math.round((x - ax) * this.sens()), dy = Math.round((y - ay) * this.sens());
    d.x = x; d.y = y;
    if (dx || dy) this.enviar({ t: "mouse_rel", dx, dy });
  }

  up(id, x, y, t) {
    const d = this.dedos.get(id);
    if (!d) return;
    this.dedos.delete(id);
    if (d.papel === "joy") {
      this._teclasNovas(new Set());
      // toque rápido sem andar = clique (botões do lado esquerdo da tela do jogo)
      if (!d.andou && t - d.t0 < TOQUE_MS) this._tap(x, y);
    }
    else if (d.papel === "cam") this.enviar({ t: "mouse_btn", button: "right", down: false });
    else if ((d.papel === "toque" && t !== Infinity) || d.papel === "mira") this._tap(x, y);
    else if (d.papel === "pinca") {
      for (const oid of d.par.ids) {
        const o = this.dedos.get(oid);
        if (o) o.papel = "ignorar";
      }
    }
  }

  analogico() {
    const j = this._papel("joy");
    if (!j) return null;
    let dx = j.x - j.cx, dy = j.y - j.cy;
    const m = Math.hypot(dx, dy);
    if (m > RAIO) { dx = (dx / m) * RAIO; dy = (dy / m) * RAIO; }
    return { cx: j.cx, cy: j.cy, x: j.cx + dx, y: j.cy + dy };
  }

  soltarTudo() {
    for (const [id, d] of this.dedos) if (d.papel === "cam") this.enviar({ t: "mouse_btn", button: "right", down: false });
    this.dedos.clear();
    this._teclasNovas(new Set());
  }

  esquecer() { this.dedos.clear(); this.teclas = new Set(); }
}

export { RAIO };
