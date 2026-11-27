// Guarda só os arquivos do app (o vídeo nunca passa por aqui).
const CACHE = "controle-pc-v1";
const ARQ = ["./", "index.html", "app.css", "manifest.webmanifest", "js/main.js", "js/conexao.js",
  "js/video.js", "js/controles.js", "js/gestos.js", "js/joystick.js", "js/coords.js", "js/layout.js",
  "icons/icon-192.png"];
self.addEventListener("install", (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ARQ)).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ks) =>
  Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.pathname.endsWith("/ws")) return;
  // rede primeiro (pega versão nova), cache se o PC não responder
  e.respondWith(fetch(e.request).then((r) => {
    if (r.ok) {
      const copia = r.clone();
      caches.open(CACHE).then((c) => c.put(e.request, copia));
    }
    return r;
  }).catch(() => caches.match(e.request)));
});
