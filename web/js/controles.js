// Controles por cima da tela: analógico (WASD) e botões configuráveis, com modo de edição.
import { joyParaTeclas } from "./joystick.js";
import { logico, tamanhoLogico } from "./tela.js";

export const ACOES = (() => {
  const l = [["key:Space", "Espaço (pular)"], ["mouse:left", "Clique esquerdo"], ["mouse:right", "Clique direito"]];
  for (const c of "EFQRGTZXCVBMHJKLNPYU") l.push([`key:Key${c}`, `Tecla ${c}`]);
  for (let i = 1; i <= 9; i++) l.push([`key:Digit${i}`, `Tecla ${i}`]);
  l.push(["key:Digit0", "Tecla 0"]);
  for (const [k, n] of [["ShiftLeft", "Shift"], ["ControlLeft", "Ctrl"], ["Tab", "Tab"], ["Enter", "Enter"],
    ["Escape", "Esc"], ["Backspace", "Apagar"], ["KeyW", "W"], ["KeyA", "A"], ["KeyS", "S"], ["KeyD", "D"],
    ["ArrowUp", "Seta ↑"], ["ArrowDown", "Seta ↓"], ["ArrowLeft", "Seta ←"], ["ArrowRight", "Seta →"],
    ["Slash", "/ (chat)"], ["F1", "F1"], ["F2", "F2"], ["F3", "F3"], ["F4", "F4"]]) l.push([`key:${k}`, n]);
  return l;
})();

export class Controles {
  constructor(raiz, { enviar, aoSelecionar, aoMudar }) {
    this.raiz = raiz;
    this.enviar = enviar;
    this.aoSelecionar = aoSelecionar;
    this.aoMudar = aoMudar;
    this.layout = null;
    this.editando = false;
    this.selecionado = null;
    this.segurados = new Set();
    this.apertados = new Map(); // id -> ação, botões "apertar" com o dedo em cima
    this.joyTeclas = new Set();
  }

  _lado() { return tamanhoLogico().h; }

  render(layout) {
    this.layout = layout;
    this.soltarTudo();
    this.raiz.innerHTML = "";
    this.raiz.style.setProperty("--op", layout.opacidade);
    document.documentElement.style.setProperty("--op", layout.opacidade);
    this._joystick(layout.joystick);
    for (const b of layout.botoes) this._botao(b);
    this.raiz.classList.toggle("editando", this.editando);
  }

  _posicionar(el, item) {
    const lado = this._lado() * item.tam;
    el.style.width = el.style.height = lado + "px";
    el.style.left = item.x * 100 + "%";
    el.style.top = item.y * 100 + "%";
    el.style.fontSize = Math.max(14, lado * 0.26) + "px";
  }

  _arrastavel(el, item, id) {
    let ini = null;
    el.addEventListener("pointerdown", (e) => {
      if (!this.editando) return;
      e.stopPropagation();
      try { el.setPointerCapture(e.pointerId); } catch {}
      const p = logico(e.clientX, e.clientY);
      ini = { x: p.x, y: p.y, ix: item.x, iy: item.y, moveu: false };
    });
    el.addEventListener("pointermove", (e) => {
      if (!this.editando || !ini) return;
      const p = logico(e.clientX, e.clientY), t = tamanhoLogico();
      const dx = p.x - ini.x, dy = p.y - ini.y;
      if (Math.hypot(dx, dy) > 6) ini.moveu = true;
      item.x = Math.min(0.98, Math.max(0.02, ini.ix + dx / t.w));
      item.y = Math.min(0.98, Math.max(0.06, ini.iy + dy / t.h));
      this._posicionar(el, item);
    });
    el.addEventListener("pointerup", () => {
      if (!this.editando || !ini) return;
      const moveu = ini.moveu; ini = null;
      if (moveu) this.aoMudar();
      else if (id) this.selecionar(id);
    });
  }

  selecionar(id) {
    this.selecionado = id;
    for (const el of this.raiz.children) el.classList.toggle("selecionado", el.dataset.id === id);
    this.aoSelecionar(id === "__joy" ? this.layout.joystick : this.layout.botoes.find((b) => b.id === id));
  }

  _joystick(item) {
    const el = document.createElement("div");
    el.className = "ctl joy";
    el.dataset.id = "__joy";
    el.innerHTML = '<div class="pino"></div>';
    this._posicionar(el, item);
    this._arrastavel(el, item, "__joy");
    const pino = el.firstChild;
    let ativo = null;
    const mover = (e) => {
      const t = tamanhoLogico(), p = logico(e.clientX, e.clientY);
      const raio = (this._lado() * item.tam) / 2;
      let dx = (p.x - item.x * t.w) / raio, dy = (p.y - item.y * t.h) / raio;
      const m = Math.hypot(dx, dy);
      if (m > 1) { dx /= m; dy /= m; }
      pino.style.transform = `translate(${dx * raio * 0.6}px, ${dy * raio * 0.6}px)`;
      this._teclasJoy(joyParaTeclas(dx, dy));
    };
    el.addEventListener("pointerdown", (e) => {
      if (this.editando) return;
      e.stopPropagation();
      try { el.setPointerCapture(e.pointerId); } catch {}
      ativo = e.pointerId;
      el.classList.add("on");
      mover(e);
    });
    el.addEventListener("pointermove", (e) => { if (!this.editando && e.pointerId === ativo) mover(e); });
    const soltar = (e) => {
      if (e.pointerId !== ativo) return;
      ativo = null;
      el.classList.remove("on");
      pino.style.transform = "";
      this._teclasJoy(new Set());
    };
    el.addEventListener("pointerup", soltar);
    el.addEventListener("pointercancel", soltar);
    this.raiz.appendChild(el);
  }

  _teclasJoy(novas) {
    for (const k of this.joyTeclas) if (!novas.has(k)) this.enviar({ t: "key", code: k, down: false });
    for (const k of novas) if (!this.joyTeclas.has(k)) this.enviar({ t: "key", code: k, down: true });
    this.joyTeclas = novas;
  }

  _acao(acao, down) {
    const [tipo, valor] = acao.split(":");
    if (tipo === "key") this.enviar({ t: "key", code: valor, down });
    else if (tipo === "mouse") this.enviar({ t: "mouse_btn", button: valor, down });
  }

  _botao(b) {
    const el = document.createElement("button");
    el.className = "ctl";
    el.dataset.id = b.id;
    el.textContent = b.rotulo;
    if (this.segurados.has(b.id)) el.classList.add("segurado");
    this._posicionar(el, b);
    this._arrastavel(el, b, b.id);
    el.addEventListener("pointerdown", (e) => {
      if (this.editando) return;
      e.stopPropagation();
      try { el.setPointerCapture(e.pointerId); } catch {}
      if (b.modo === "segurar") {
        const on = !this.segurados.has(b.id);
        on ? this.segurados.add(b.id) : this.segurados.delete(b.id);
        el.classList.toggle("segurado", on);
        this._acao(b.acao, on);
      } else {
        el.classList.add("on");
        this.apertados.set(b.id, b.acao);
        this._acao(b.acao, true);
        navigator.vibrate?.(12);
      }
    });
    const soltar = () => {
      if (this.editando || b.modo === "segurar" || !this.apertados.has(b.id)) return;
      el.classList.remove("on");
      this.apertados.delete(b.id);
      this._acao(b.acao, false);
    };
    el.addEventListener("pointerup", soltar);
    el.addEventListener("pointercancel", soltar);
    this.raiz.appendChild(el);
  }

  soltarTudo() {
    this._teclasJoy(new Set());
    for (const acao of this.apertados.values()) this._acao(acao, false);
    this.apertados.clear();
    if (!this.layout) return;
    for (const id of this.segurados) {
      const b = this.layout.botoes.find((x) => x.id === id);
      if (b) this._acao(b.acao, false);
    }
    this.segurados.clear();
  }

  // O PC soltou tudo sozinho (sinal caiu): só limpa o visual, sem mandar nada.
  esquecerApertos() {
    this.segurados.clear();
    this.apertados.clear();
    this.joyTeclas = new Set();
    for (const el of this.raiz.children) el.classList.remove("on", "segurado");
  }

  setEditando(on) {
    this.editando = on;
    this.selecionado = null;
    this.soltarTudo();
    this.render(this.layout);
  }
}
