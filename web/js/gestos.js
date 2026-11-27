// Dois dedos: pinça (zoom na imagem do celular) ou arrastar junto (girar câmera).
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const meio = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });

export function classificarDoisDedos(a0, b0, a1, b1, limiarPinca = 0.12, limiarArrasto = 8) {
  const d0 = dist(a0, b0) || 1;
  const variacao = Math.abs(dist(a1, b1) / d0 - 1);
  if (variacao > limiarPinca) return "pinca";
  const m0 = meio(a0, b0), m1 = meio(a1, b1);
  if (dist(m0, m1) > limiarArrasto) return "arrastar";
  return null;
}

export { dist, meio };
