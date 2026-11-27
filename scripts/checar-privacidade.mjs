// Antes de publicar: procura dados pessoais nos arquivos que vão pro GitHub.
// Uso: node scripts/checar-privacidade.mjs   (sai com erro se achar algo)
import { execSync } from "node:child_process";
import { readFileSync } from "node:fs";
import os from "node:os";
import { pathToFileURL } from "node:url";

const PLACEHOLDERS = /^(seu-pc\.xxxx|pc\.exemplo|<pc>\.<tailnet>|nome-do-pc\.seu-tailnet|exemplo\.tailnet)\.ts\.net$/i;
const BINARIOS = /\.(png|ico|jpg|jpeg|gif|webp|mp4|zip|ipa|exe)$/i;
const IGNORAR = new Set(["web/tests/privacidade.test.mjs"]); // só tem dados falsos de teste

const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

export function procurar(arquivo, texto, seg) {
  const achados = [];
  const add = (motivo, trecho) => achados.push({ arquivo, motivo, trecho: trecho.slice(0, 80) });

  for (const m of texto.matchAll(/\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.ts\.net\b/gi))
    if (!PLACEHOLDERS.test(m[0]) && !/^<[^>]+>/.test(m[0])) add("endereço Tailscale", m[0]);
  for (const m of texto.matchAll(/discord(?:app)?\.com\/api\/webhooks\/\d+/gi)) add("webhook do Discord", m[0]);
  for (const m of texto.matchAll(/hc-ping\.com\/[0-9a-f-]{6,}/gi)) add("link do healthchecks", m[0]);
  for (const m of texto.matchAll(/[a-z]:\\{1,2}users\\{1,2}(?!<)[^\\\s"'`]+/gi)) add("caminho pessoal", m[0]);
  for (const m of texto.matchAll(/[\w.+-]+@(gmail|hotmail|outlook|icloud|yahoo|live)\.com/gi)) add("e-mail", m[0]);
  for (const e of seg.emails || []) if (e && texto.toLowerCase().includes(e.toLowerCase())) add("e-mail", e);
  if (seg.usuario && seg.usuario.length >= 3) {
    const r = new RegExp(`(^|[^a-z0-9])${esc(seg.usuario)}([^a-z0-9]|$)`, "i");
    if (r.test(texto)) add("usuário", seg.usuario);
  }
  for (const n of [seg.pc, ...(seg.outros || [])])
    if (n && n.length >= 3 && texto.toLowerCase().includes(n.toLowerCase())) add(n === seg.pc ? "nome do PC" : "nome pessoal", n);
  return achados;
}

function sh(cmd) {
  try { return execSync(cmd, { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim(); } catch { return ""; }
}

function segredosDoPc() {
  const emails = [sh("git config --global user.email")].filter(Boolean);
  const outros = [sh("git config --global user.name")].filter(Boolean);
  const ts = sh("tailscale status --json");
  if (ts) {
    try {
      const j = JSON.parse(ts);
      if (j.Self?.DNSName) outros.push(j.Self.DNSName.replace(/\.$/, ""));
      if (j.MagicDNSSuffix) outros.push(j.MagicDNSSuffix);
      if (j.Self?.HostName) outros.push(j.Self.HostName);
    } catch {}
  }
  return { usuario: process.env.USERNAME || os.userInfo().username, pc: process.env.COMPUTERNAME || os.hostname(), emails, outros };
}

function main() {
  const seg = segredosDoPc();
  const arquivos = sh("git ls-files --cached --others --exclude-standard").split(/\r?\n/).filter(Boolean);
  let achados = [];
  for (const a of arquivos) {
    if (BINARIOS.test(a) || IGNORAR.has(a)) continue;
    let t;
    try { t = readFileSync(a, "utf8"); } catch { continue; }
    achados = achados.concat(procurar(a, t, seg));
  }
  if (achados.length) {
    console.error(`❌ ${achados.length} dado(s) pessoal(is) encontrado(s):`);
    for (const x of achados) console.error(`  ${x.arquivo}: ${x.motivo} → ${x.trecho}`);
    process.exit(1);
  }
  console.log(`✅ Nenhum dado pessoal em ${arquivos.length} arquivos (conferi: usuário, nome do PC, e-mail, nome do git, caminhos, .ts.net, webhook, healthchecks).`);
}

if (import.meta.url === pathToFileURL(process.argv[1] || "").href) main();
