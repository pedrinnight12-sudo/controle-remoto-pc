// Celular em pé (trava de rotação ligada): o app gira sozinho e trabalha numa tela "lógica" deitada.
export function tamanhoLogico(janela = window) {
  const girado = janela.innerHeight > janela.innerWidth;
  return girado
    ? { w: janela.innerHeight, h: janela.innerWidth, girado }
    : { w: janela.innerWidth, h: janela.innerHeight, girado };
}

// Converte o ponto do dedo na tela física para a tela lógica (paisagem).
// Giro de 90° no sentido horário: o topo lógico fica do lado direito do celular em pé.
export function logico(clientX, clientY, janela = window) {
  if (janela.innerHeight > janela.innerWidth) return { x: clientY, y: janela.innerWidth - clientX };
  return { x: clientX, y: clientY };
}
