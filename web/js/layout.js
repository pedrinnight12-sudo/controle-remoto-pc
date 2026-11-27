// Posições dos controles (frações da tela), salvas no aparelho.
const CHAVE = "layout";

export function layoutPadrao() {
  return {
    versao: 1,
    opacidade: 0.55,
    joystick: { x: 0.13, y: 0.72, tam: 0.34 },
    botoes: [
      { id: "pulo", rotulo: "PULO", acao: "key:Space", modo: "apertar", x: 0.86, y: 0.74, tam: 0.22 },
      { id: "e", rotulo: "E", acao: "key:KeyE", modo: "apertar", x: 0.72, y: 0.82, tam: 0.14 },
      { id: "f", rotulo: "F", acao: "key:KeyF", modo: "apertar", x: 0.74, y: 0.6, tam: 0.14 },
      { id: "clique", rotulo: "🖱️", acao: "mouse:left", modo: "apertar", x: 0.9, y: 0.48, tam: 0.14 },
    ],
  };
}

function valido(l) {
  return l && typeof l === "object" && typeof l.opacidade === "number" && l.joystick &&
    Array.isArray(l.botoes) && l.botoes.every((b) => typeof b.acao === "string" && typeof b.x === "number");
}

export function carregarLayout(storage) {
  try {
    const l = JSON.parse(storage.getItem(CHAVE));
    if (valido(l)) return l;
  } catch {}
  return layoutPadrao();
}

export function salvarLayout(storage, l) {
  try { storage.setItem(CHAVE, JSON.stringify(l)); } catch {}
}

export function exportarLayout(l) {
  return JSON.stringify(l);
}

export function importarLayout(texto) {
  try {
    const l = JSON.parse(texto);
    return valido(l) ? l : null;
  } catch {
    return null;
  }
}
