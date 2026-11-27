// Analógico → teclas W A S D (8 direções).
const SEN_22 = 0.383; // sen(22,5°)

export function joyParaTeclas(dx, dy, zona = 0.25) {
  const mag = Math.hypot(dx, dy);
  const teclas = new Set();
  if (mag < zona) return teclas;
  const nx = dx / mag, ny = dy / mag;
  if (ny < -SEN_22) teclas.add("KeyW");
  if (ny > SEN_22) teclas.add("KeyS");
  if (nx < -SEN_22) teclas.add("KeyA");
  if (nx > SEN_22) teclas.add("KeyD");
  return teclas;
}
