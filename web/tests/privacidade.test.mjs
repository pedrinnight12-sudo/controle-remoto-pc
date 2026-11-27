import test from "node:test";
import assert from "node:assert/strict";
import { procurar } from "../../scripts/checar-privacidade.mjs";

// Dados FALSOS só para testar o verificador (este arquivo é ignorado na varredura).
const seg = { usuario: "fulano", pc: "DESKTOP-ABC123", emails: ["fulano@gmail.com"] };
const BS = String.fromCharCode(92); // barra invertida

test("acha endereço real do tailscale", () => {
  assert.equal(procurar("x.md", "abra https://meu-pc.tail1234.ts.net agora", seg).length, 1);
});
test("placeholders do guia passam", () => {
  assert.equal(procurar("x.md", "https://seu-pc.xxxx.ts.net e https://pc.exemplo.ts.net e <pc>.<tailnet>.ts.net", seg).length, 0);
});
test("acha usuário, PC, e-mail, caminho e links secretos", () => {
  const t = `C:${BS}Users${BS}fulano${BS}a DESKTOP-ABC123 fulano@gmail.com https://discord.com/api/webhooks/1/abc https://hc-ping.com/1234-abcd`;
  const achados = procurar("x.md", t, seg).map((a) => a.motivo);
  for (const m of ["usuário", "nome do PC", "e-mail", "caminho pessoal", "webhook do Discord", "link do healthchecks"])
    assert.ok(achados.includes(m), m + " => " + achados.join(","));
});
test("texto limpo passa", () => {
  assert.equal(procurar("x.md", `Controle remoto do PC. C:${BS}Users${BS}<voce>${BS}`, seg).length, 0);
});
