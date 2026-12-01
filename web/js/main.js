import { Conexao, urlDoServidor } from "./conexao.js";
import { Video, temWebCodecs } from "./video.js";
import { Controles, ACOES } from "./controles.js";
import { classificarDoisDedos, dist, meio } from "./gestos.js";
import { toqueParaPc, limitarVista } from "./coords.js";
import { carregarLayout, salvarLayout, layoutPadrao, exportarLayout, importarLayout } from "./layout.js";
import { logico, tamanhoLogico } from "./tela.js";
import { GestosJogo } from "./jogo.js";
import { Diagnostico, VERSAO } from "./diag.js";

const $ = (id) => document.getElementById(id);
// Tudo trabalha numa tela "lógica" deitada (o app gira sozinho se o celular estiver em pé).
const lx = (e) => logico(e.clientX, e.clientY).x;
const ly = (e) => logico(e.clientX, e.clientY).y;
const palcoRect = () => { const t = tamanhoLogico(); return { left: 0, top: 0, width: t.w, height: t.h }; };
function aplicarGiro() {
  const t = tamanhoLogico(), r = document.getElementById("raiz");
  r.style.width = t.w + "px"; r.style.height = t.h + "px";
  r.style.left = t.girado ? window.innerWidth + "px" : "0px";
  r.style.transform = t.girado ? "rotate(90deg)" : "";
}
const store = (() => { try { localStorage.setItem("_t", "1"); return localStorage; } catch { return { getItem: () => null, setItem: () => {} }; } })();
const pref = (k, padrao) => store.getItem(k) ?? padrao;

// ---------------- estado ----------------
const S = {
  modo: pref("modo", "jogo") === "mouse" ? "mouse" : "jogo",      // jogo | mouse
  zoomTravado: false,
  vista: { zoom: 1, panX: 0, panY: 0 },
  sens: parseFloat(pref("sens", "2")),
  esticar: pref("esticar", "1") === "1",
  jpeg: !temWebCodecs(),
  conectado: false,
  layout: carregarLayout(store),
};

// ---------------- vídeo + conexão ----------------
const canvas = $("tela");
const video = new Video(canvas, () => {
  S.jpeg = true;
  toast("Este aparelho não decodifica H.264 aqui. Usando modo foto (mais lento).");
  pedirVideo();
});
let con = null;
const diag = new Diagnostico();
video.aoDesenhar = () => diag.desenhou(performance.now());
let mostrarDiag = pref("diag", "1") === "1";
setInterval(() => {
  const el = $("diag");
  el.hidden = !mostrarDiag || !S.conectado;
  if (!el.hidden) el.textContent = diag.texto(performance.now());
}, 500);

function pedirVideo() {
  if (!S.conectado) return;
  con.enviar({ t: "video", on: document.visibilityState === "visible", jpeg: S.jpeg });
}

function iniciarConexao() {
  con?.fechar();
  const url = urlDoServidor(store.getItem("servidor"));
  con = new Conexao({ url, aoMensagem, aoEstado, aoPing: () => diag.enviouPing(performance.now()),
    aoBinario: (b) => { diag.recebeu(performance.now()); video.receber(b); } });
  if (!url) { aoEstado("sem-endereco"); abrirConfig(); return; }
  con.conectar();
}

function aoEstado(st) {
  S.conectado = st === "ok";
  $("status").className = "ponto " + (st === "ok" ? "ok" : st === "conectando" ? "meio" : "");
  const textos = {
    conectando: "Conectando ao PC…",
    caiu: "Sem conexão com o PC. Tentando de novo…",
    desligado: "O controle está DESLIGADO no PC (ícone perto do relógio).",
    substituido: "Outro aparelho conectou no PC.",
    "sem-endereco": "Coloque o endereço do PC nas configurações ⚙️",
  };
  if (st === "ok") {
    pedirVideo();
    $("vazio-texto").textContent = "Esperando a imagem…";
  } else {
    $("vazio").hidden = false;
    $("vazio-texto").textContent = textos[st] || "";
  }
  $("vazio-botao").hidden = st !== "substituido";
}

video.aoPrimeiroQuadro = () => { $("vazio").hidden = true; };

function aoMensagem(m) {
  if (m.t === "pong") { diag.chegouPong(performance.now()); return; }
  if (m.t === "soltou") {
    controles.esquecerApertos(); jogo.esquecer(); desenharAnalogico();
    toast("O sinal caiu e o PC soltou as teclas. Aperte de novo o que estava segurando.", 4000);
  } else if (m.t === "hello") {
    controles.esquecerApertos(); jogo.esquecer(); desenharAnalogico();
    preencherJanelas(m.janelas, m.sel);
    $("sel-qualidade").value = m.qualidade;
    (m.alertas || []).slice(-1).forEach((a) => toast(a));
  } else if (m.t === "janelas") {
    preencherJanelas(m.janelas, m.sel);
  } else if (m.t === "config") {
    video.aoPrimeiroQuadro = () => { $("vazio").hidden = true; };
    video.configurar(m);
  } else if (m.t === "alerta") {
    toast(m.texto, 10000);
    navigator.vibrate?.([200, 100, 200]);
  }
}

function preencherJanelas(lista, sel) {
  const s = $("sel-janela");
  s.innerHTML = "";
  if (!lista.length) s.add(new Option("Sem Roblox aberto", ""));
  for (const j of lista) s.add(new Option(j.label, j.id));
  s.value = sel ?? (lista[0]?.id ?? "");
}

$("sel-janela").onchange = (e) => e.target.value && con.enviar({ t: "select", id: Number(e.target.value) });
$("sel-qualidade").onchange = (e) => con.enviar({ t: "quality", q: e.target.value });
$("vazio-botao").onclick = () => iniciarConexao();

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden") { controles.soltarTudo(); jogo.soltarTudo(); con?.enviar({ t: "release" }); }
  pedirVideo();
});

// ---------------- toast ----------------
let toastTimer;
function toast(texto, ms = 5000) {
  const t = $("toast");
  t.textContent = texto;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), ms);
}
$("toast").onclick = () => ($("toast").hidden = true);

// ---------------- barra ----------------
let barraTimer;
function mostrarBarra() {
  $("barra").classList.remove("escondida");
  clearTimeout(barraTimer);
  barraTimer = setTimeout(() => {
    if (document.activeElement?.tagName !== "SELECT") $("barra").classList.add("escondida");
  }, 5000);
}
$("puxador").onclick = mostrarBarra;
$("barra").addEventListener("pointerdown", mostrarBarra);

function aplicarModo() {
  $("b-modo").textContent = S.modo === "jogo" ? "🎮 Jogo" : "🖱️ Mouse";
  $("b-zoom").hidden = S.modo === "jogo";
  if (S.modo === "jogo") aplicarVista({ zoom: 1, panX: 0, panY: 0 });
  $("controles").classList.toggle("oculto", S.modo === "mouse" && !controles.editando);
}
$("b-modo").onclick = () => {
  S.modo = S.modo === "jogo" ? "mouse" : "jogo";
  jogo.soltarTudo();
  store.setItem("modo", S.modo);
  controles.soltarTudo();
  aplicarModo();
};
$("b-zoom").onclick = () => {
  S.zoomTravado = !S.zoomTravado;
  $("b-zoom").classList.toggle("ativo", S.zoomTravado);
  toast(S.zoomTravado ? "Zoom travado: dois dedos só mexem na imagem (não giram a câmera)." : "Zoom destravado: dois dedos juntos giram a câmera.", 2500);
};
$("b-1x").onclick = () => aplicarVista({ zoom: 1, panX: 0, panY: 0 });

// ---------------- zoom da imagem ----------------
function aplicarVista(v) {
  S.vista = limitarVista(v, palcoRect());
  const { zoom, panX, panY } = S.vista;
  canvas.style.transform = zoom === 1 ? "" : `translate(${panX}px, ${panY}px) scale(${zoom})`;
  $("b-1x").hidden = zoom === 1;
}

// ---------------- toques na tela (mouse / câmera / zoom) ----------------
const dedos = new Map();
let gesto = null; // {tipo:'um'|'dois', ...}

function pontoPc(x, y) {
  return toqueParaPc(x, y, S.vista, palcoRect(), video.largura || 16, video.altura || 9, S.esticar);
}

function mira(x, y) {
  const m = $("mira");
  m.hidden = false;
  m.style.left = x + "px"; m.style.top = y + "px";
  m.classList.remove("pisca"); void m.offsetWidth; m.classList.add("pisca");
}

const palco = $("palco");
palco.addEventListener("pointerdown", (e) => {
  if (controles.editando || !S.conectado) return; // editando botões: não clica no jogo
  if (S.modo === "jogo") {
    try { palco.setPointerCapture(e.pointerId); } catch {}
    jogo.down(e.pointerId, lx(e), ly(e), performance.now()); desenharAnalogico(); return;
  }
  try { palco.setPointerCapture(e.pointerId); } catch {}
  dedos.set(e.pointerId, { x: lx(e), y: ly(e) });
  if (dedos.size === 1) {
    gesto = { tipo: "um", ini: { x: lx(e), y: ly(e) }, t: performance.now(), arrastando: false,
      longo: setTimeout(() => cliqueLongo(lx(e), ly(e)), 550) };
  } else if (dedos.size === 2) {
    if (gesto?.tipo === "um") clearTimeout(gesto.longo);
    if (gesto?.arrastando) con.enviar({ t: "mouse_btn", button: "left", down: false });
    const [a, b] = [...dedos.values()];
    gesto = { tipo: "dois", a0: { ...a }, b0: { ...b }, ult: meio(a, b), d0: dist(a, b), vista0: { ...S.vista }, decisao: null };
  }
});

palco.addEventListener("pointermove", (e) => {
  if (S.modo === "jogo") { jogo.move(e.pointerId, lx(e), ly(e)); desenharAnalogico(); return; }
  if (!dedos.has(e.pointerId)) return;
  dedos.set(e.pointerId, { x: lx(e), y: ly(e) });
  if (!gesto) return;
  if (gesto.tipo === "um") {
    const d = Math.hypot(lx(e) - gesto.ini.x, ly(e) - gesto.ini.y);
    if (!gesto.arrastando && d > 12) {
      clearTimeout(gesto.longo);
      const p = pontoPc(gesto.ini.x, gesto.ini.y);
      if (!p) return;
      gesto.arrastando = true;
      con.enviar({ t: "mouse_abs", ...p });
      con.enviar({ t: "mouse_btn", button: "left", down: true });
    }
    if (gesto.arrastando) {
      const p = pontoPc(lx(e), ly(e));
      if (p) con.enviar({ t: "mouse_abs", ...p });
    }
  } else if (gesto.tipo === "dois" && dedos.size >= 2) {
    const [a, b] = [...dedos.values()];
    if (!gesto.decisao) {
      const c = classificarDoisDedos(gesto.a0, gesto.b0, a, b);
      if (!c) return;
      gesto.decisao = c === "arrastar" && !S.zoomTravado ? "rolar" : "zoom";
      if (gesto.decisao === "rolar") {
        const p = pontoPc(meio(gesto.a0, gesto.b0).x, meio(gesto.a0, gesto.b0).y);
        if (p) con.enviar({ t: "mouse_abs", ...p });
        gesto.refY = meio(a, b).y;
      }
    }
    const m = meio(a, b);
    if (gesto.decisao === "rolar") {
      const passos = Math.trunc((m.y - gesto.refY) / 25); // dedos sobem → rola pra baixo
      if (passos) { con.enviar({ t: "wheel", n: passos }); gesto.refY += passos * 25; }
    } else {
      // zoom ancorado no meio dos dedos + arrastar a imagem
      const r = palcoRect();
      const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
      const v0 = gesto.vista0;
      const z = v0.zoom * (dist(a, b) / (gesto.d0 || 1));
      const m0 = meio(gesto.a0, gesto.b0);
      // ponto da imagem sob o meio inicial continua sob o meio atual
      const bx = (m0.x - cx - v0.panX) / v0.zoom, by = (m0.y - cy - v0.panY) / v0.zoom;
      aplicarVista({ zoom: z, panX: m.x - cx - bx * z, panY: m.y - cy - by * z });
    }
  }
});

function cliqueLongo(x, y) {
  if (!gesto || gesto.tipo !== "um" || gesto.arrastando) return;
  const p = pontoPc(x, y);
  if (!p) return;
  gesto.feito = true;
  mira(x, y);
  navigator.vibrate?.(30);
  con.enviar({ t: "mouse_abs", ...p });
  con.enviar({ t: "click", button: "right" });
}

function fimDedo(e) {
  if (S.modo === "jogo") {
    jogo.up(e.pointerId, lx(e), ly(e), e.type === "pointerup" ? performance.now() : Infinity);
    desenharAnalogico(); return;
  }
  if (!dedos.has(e.pointerId)) return;
  dedos.delete(e.pointerId);
  if (!gesto) return;
  if (gesto.tipo === "um") {
    clearTimeout(gesto.longo);
    if (gesto.arrastando) con.enviar({ t: "mouse_btn", button: "left", down: false });
    else if (!gesto.feito && e.type === "pointerup") {
      const p = pontoPc(lx(e), ly(e));
      if (p) {
        mira(lx(e), ly(e));
        con.enviar({ t: "mouse_abs", ...p });
        con.enviar({ t: "click", button: "left" });
      }
    }
    gesto = null;
  } else if (gesto.tipo === "dois" && dedos.size < 2) {
    gesto = dedos.size ? { tipo: "nada" } : null;
  } else if (!dedos.size) gesto = null;
}
palco.addEventListener("pointerup", fimDedo);
palco.addEventListener("pointercancel", fimDedo);
document.addEventListener("gesturestart", (e) => e.preventDefault());
document.addEventListener("contextmenu", (e) => e.preventDefault());

// ---------------- modo jogo (igual Roblox no celular) ----------------
const jogo = new GestosJogo({
  largura: () => tamanhoLogico().w,
  flutuante: () => false, // analógico fixo (desenhado pelos controles)
  altura: () => tamanhoLogico().h,
  enviar: (m) => con?.enviar(m),
  pontoPc: (x, y) => pontoPc(x, y),
  sens: () => S.sens,
});
function desenharAnalogico() {
  const a = jogo.analogico(), el = $("analogico");
  el.hidden = !a;
  if (!a) return;
  el.style.left = a.cx + "px"; el.style.top = a.cy + "px";
  el.firstElementChild.style.transform = `translate(${a.x - a.cx}px, ${a.y - a.cy}px)`;
}

// ---------------- controles na tela ----------------
const controles = new Controles($("controles"), {
  enviar: (m) => con?.enviar(m),
  aoSelecionar: abrirEditor,
  aoMudar: () => salvarLayout(store, S.layout),
});
controles.render(S.layout);
aplicarModo();
window.addEventListener("resize", () => { aplicarGiro(); controles.render(S.layout); aplicarVista(S.vista); });
aplicarGiro();
canvas.classList.toggle("esticar", S.esticar);

// ---------------- edição ----------------
const edAcao = $("ed-acao");
for (const [v, n] of ACOES) edAcao.add(new Option(n, v));
let emEdicao = null;

$("b-editar").onclick = () => {
  controles.setEditando(true);
  aplicarModo();
  $("barra-edicao").hidden = false;
  $("barra").classList.add("escondida");
};
$("ed-pronto").onclick = () => {
  controles.setEditando(false);
  $("barra-edicao").hidden = true;
  $("editor").hidden = true;
  salvarLayout(store, S.layout);
  aplicarModo();
};
$("ed-novo").onclick = () => {
  const b = { id: "b" + Date.now().toString(36), rotulo: "1", acao: "key:Digit1", modo: "apertar", x: 0.5, y: 0.5, tam: 0.14 };
  S.layout.botoes.push(b);
  controles.render(S.layout);
  controles.selecionar(b.id);
  salvarLayout(store, S.layout);
};
function abrirEditor(b) {
  emEdicao = b;
  if (!b) return;
  const ehJoy = b === S.layout.joystick;
  for (const id of ["ed-rotulo", "ed-acao", "ed-modo"]) $(id).closest("label").hidden = ehJoy;
  $("ed-apagar").hidden = ehJoy;
  $("ed-rotulo").value = b.rotulo;
  edAcao.value = b.acao;
  $("ed-modo").value = b.modo;
  $("ed-tam").value = b.tam;
  $("editor").className = "painel " + (b.x < 0.5 ? "dir" : "esq");
  $("editor").hidden = false;
}
function edMudou() {
  if (!emEdicao) return;
  if (emEdicao !== S.layout.joystick) {
    emEdicao.rotulo = $("ed-rotulo").value || "?";
    emEdicao.acao = edAcao.value;
    emEdicao.modo = $("ed-modo").value;
  }
  emEdicao.tam = parseFloat($("ed-tam").value);
  controles.render(S.layout);
  controles.selecionar(emEdicao === S.layout.joystick ? "__joy" : emEdicao.id);
  salvarLayout(store, S.layout);
}
["ed-rotulo", "ed-modo", "ed-tam"].forEach((id) => $(id).addEventListener("input", edMudou));
edAcao.addEventListener("change", () => {
  const n = ACOES.find(([v]) => v === edAcao.value)?.[1] || "";
  if ($("ed-rotulo").value.length <= 2 || $("ed-rotulo").value === "?") $("ed-rotulo").value = n.replace(/^Tecla /, "").slice(0, 6);
  edMudou();
});
$("ed-fechar").onclick = () => ($("editor").hidden = true);
$("ed-apagar").onclick = () => {
  if (!emEdicao) return;
  S.layout.botoes = S.layout.botoes.filter((b) => b !== emEdicao);
  emEdicao = null;
  $("editor").hidden = true;
  controles.render(S.layout);
  salvarLayout(store, S.layout);
};

// ---------------- configurações ----------------
function abrirConfig() {
  const ehWebDoPc = location.protocol.startsWith("http") && !window.Capacitor;
  $("cf-servidor-linha").hidden = ehWebDoPc;
  $("cf-servidor").value = store.getItem("servidor") || "";
  $("cf-opacidade").value = S.layout.opacidade;
  $("cf-sens").value = S.sens;
  $("cf-info").textContent = `App ${VERSAO} · Vídeo: ${S.jpeg ? "modo foto (JPEG)" : "H.264 (WebCodecs)"} · recebido ${(video.bytes / 1048576).toFixed(1)} MB nesta sessão`;
  $("config").hidden = false;
}
$("b-config").onclick = abrirConfig;
$("cf-fechar").onclick = () => ($("config").hidden = true);
$("cf-opacidade").oninput = (e) => { S.layout.opacidade = parseFloat(e.target.value); controles.render(S.layout); salvarLayout(store, S.layout); };
$("cf-esticar").checked = S.esticar;
$("cf-esticar").onchange = (e) => { S.esticar = e.target.checked; store.setItem("esticar", S.esticar ? "1" : "0"); canvas.classList.toggle("esticar", S.esticar); };
$("cf-diag").checked = mostrarDiag;
$("cf-diag").onchange = (e) => { mostrarDiag = e.target.checked; store.setItem("diag", mostrarDiag ? "1" : "0"); };
$("cf-sens").oninput = (e) => { S.sens = parseFloat(e.target.value); store.setItem("sens", S.sens); };
$("cf-reset").onclick = () => { S.layout = layoutPadrao(); controles.render(S.layout); salvarLayout(store, S.layout); toast("Layout padrão restaurado.", 2000); };
$("cf-exportar").onclick = async () => {
  try { await navigator.clipboard.writeText(exportarLayout(S.layout)); toast("Layout copiado.", 2000); }
  catch { prompt("Copie o layout:", exportarLayout(S.layout)); }
};
$("cf-importar").onclick = async () => {
  let t = null;
  try { t = await navigator.clipboard.readText(); } catch {}
  if (!t) t = prompt("Cole o layout:");
  const l = t && importarLayout(t);
  if (!l) return toast("Layout inválido.", 2500);
  S.layout = l; controles.render(S.layout); salvarLayout(store, S.layout); toast("Layout importado.", 2000);
};
$("cf-salvar").onclick = () => {
  const v = $("cf-servidor").value.trim();
  if (v) store.setItem("servidor", v);
  $("config").hidden = true;
  iniciarConexao();
};

// ---------------- digitar ----------------
$("b-teclado").onclick = () => { $("digitar").hidden = false; $("dg-texto").focus(); };
$("dg-fechar").onclick = () => ($("digitar").hidden = true);
$("dg-enviar").onclick = () => {
  con.enviar({ t: "text", s: $("dg-texto").value, enter: $("dg-enter").checked });
  $("dg-texto").value = "";
  $("digitar").hidden = true;
};
$("dg-texto").addEventListener("keydown", (e) => { if (e.key === "Enter") $("dg-enviar").click(); });

// ---------------- início ----------------
if ("serviceWorker" in navigator && location.protocol === "https:") navigator.serviceWorker.register("sw.js").catch(() => {});
mostrarBarra();
iniciarConexao();
