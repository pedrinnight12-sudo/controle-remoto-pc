// Toque na tela do celular → ponto (0–1) na janela do PC, considerando zoom/pan e tarjas.
// A imagem é desenhada "contain" no canvas e o canvas recebe
// transform: translate(panX, panY) scale(zoom) com origem no centro.
export function toqueParaPc(tx, ty, view, rect, videoW, videoH, esticar = false) {
  const cx = rect.left + rect.width / 2, cy = rect.top + rect.height / 2;
  const bx = cx + (tx - cx - view.panX) / view.zoom;
  const by = cy + (ty - cy - view.panY) / view.zoom;
  const esc = Math.min(rect.width / videoW, rect.height / videoH);
  const w = esticar ? rect.width : videoW * esc, h = esticar ? rect.height : videoH * esc;
  const ox = rect.left + (rect.width - w) / 2, oy = rect.top + (rect.height - h) / 2;
  const x = (bx - ox) / w, y = (by - oy) / h;
  if (x < 0 || x > 1 || y < 0 || y > 1) return null;
  return { x, y };
}

// Mantém o zoom dentro de 1–5 e não deixa a imagem sair da tela.
export function limitarVista(v, rect) {
  const zoom = Math.min(5, Math.max(1, v.zoom));
  const maxX = (rect.width * (zoom - 1)) / 2, maxY = (rect.height * (zoom - 1)) / 2;
  return {
    zoom,
    panX: Math.min(maxX, Math.max(-maxX, v.panX)),
    panY: Math.min(maxY, Math.max(-maxY, v.panY)),
  };
}
