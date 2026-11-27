# Controle Remoto do PC — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** .exe Windows (tela H.264 + teclado/mouse + vigia) e app de celular (PWA + .ipa Capacitor) para vigiar/mexer no Roblox pelo Tailscale.

**Architecture:** Servidor Python (aiohttp) só em 127.0.0.1:8765, exposto pelo `tailscale serve` (HTTPS). Vídeo: ffmpeg gdigrab recortado na janela do Roblox → H.264 Annex-B → WebSocket binário → WebCodecs. Mesma pasta `web/` serve o PWA e é empacotada pelo Capacitor.

**Tech Stack:** Python 3.12, aiohttp, pystray, Pillow, psutil, PyInstaller, pytest; ffmpeg 9 (embutido); JS puro (ES modules), `node --test`; Capacitor 6 iOS; GitHub Actions macos-latest.

**Spec:** `docs/superpowers/specs/2026-11-27-controle-remoto-design.md`

## Global Constraints
- Servidor escuta só em `127.0.0.1`; porta padrão `8765`.
- WebSocket só com `Origin` igual ao host da requisição ou `capacitor://localhost` / `http://localhost` (app iOS).
- Presets: economia 480p/5fps/250k (padrão) · normal 720p/15fps/900k · alta 1080p/30fps/2500k.
- Sem ping por 3 s ou desconexão → soltar todas teclas/botões.
- Vigia: amostra a cada 10 s; parado = tela igual por 5 min (config `minutos_parado`); máx. 1 alerta/10 min global (teste ignora).
- Healthchecks: GET a cada 60 s se `healthchecks_url` não vazio.
- Config: `%APPDATA%\ControleRemotoPC\config.json`; log `log.txt` na mesma pasta.
- Nada de nome de PC, `.ts.net`, usuário, e-mail, caminho pessoal ou URL de webhook no repositório.
- Textos da interface em PT-BR.

## Review Focus
- Celular perde sinal no meio de "W apertado" → personagem para em ≤3 s (teste `test_watchdog_release_on_timeout`).
- Janela do Roblox some/muda de tamanho durante a transmissão → vídeo reinicia na nova área ou cai pro monitor principal, sem travar o servidor (teste `test_capture_region_fallback`).
- Rede lenta no 4G → não acumular atraso: fila cheia descarta não-chave (teste `test_sender_drops_delta_when_backlogged`).
- Toque com zoom/pan aplicado → clique cai no ponto certo do PC (teste `touch→pc com zoom 2x deslocado`).
- Dois Roblox, um fecha → alerta nomeia o certo e o seletor atualiza (teste `test_watch_closed_names_window`).

---

### Task 1: Base do repo + config + keymap
**Files:** Create `.gitignore`, `server/requirements.txt`, `server/controle/__init__.py`, `server/controle/config.py`, `server/controle/keymap.py`, `server/tests/test_config.py`, `server/tests/test_keymap.py`
**Interfaces — Produces:**
- `config.load(path=None) -> dict` (cria com padrões: `porta=8765, webhook_url="", healthchecks_url="", minutos_parado=5, vigia=True, qualidade="economia"`), `config.save(cfg, path=None)`, `config.app_dir() -> Path`.
- `keymap.scan_code(code: str) -> tuple[int, bool] | None` (scan, extended) para `KeyA..KeyZ, Digit0..9, Space, Enter, Escape, Tab, ShiftLeft, ControlLeft, AltLeft, Backspace, ArrowUp/Down/Left/Right (extended), F1..F12`.
- [ ] Tests: `scan_code("KeyW")==(0x11,False)`, `scan_code("Space")==(0x39,False)`, `scan_code("ArrowUp")==(0x48,True)`, `scan_code("Nada") is None`; load em tmp cria arquivo com padrões e preserva chaves extras.
- [ ] Rodar falhar → implementar → passar → commit.

### Task 2: Input (SendInput) com estado e soltar-tudo
**Files:** `server/controle/inputs.py`, `server/tests/test_inputs.py`
**Produces:** `class InputState(backend)` com `key(code, down)`, `mouse_btn(button, down)`, `mouse_abs(x, y, rect)` (x,y 0–1 dentro de `rect=(l,t,w,h)` em pixels de tela virtual), `mouse_rel(dx, dy)`, `text(s, enter)`, `release_all()`, `pressed -> set`. `WinBackend` (ctypes SendInput, KEYEVENTF_SCANCODE, MOUSEEVENTF_ABSOLUTE|VIRTUALDESK, KEYEVENTF_UNICODE). Testes usam backend falso que grava chamadas.
- [ ] Tests: key down duas vezes não duplica; `release_all` solta W e botão direito apertados; mouse_abs(0.5,0.5,(100,200,800,600)) → ponto (500,500); código desconhecido ignorado.
- [ ] `test_watchdog_release_on_timeout`: `InputState` + `PingWatch(timeout=3)` com relógio falso → após 3,1 s sem ping, release chamado.

### Task 3: Janelas do Roblox
**Files:** `server/controle/janelas.py`, `server/tests/test_janelas.py`
**Produces:** `listar_roblox() -> list[dict(id=hwnd, pid, rect=(l,t,w,h), label)]` (EnumWindows visíveis de processo `RobloxPlayerBeta.exe`, ordem por (left, top), label "Roblox N"), `rotular(lista)` (pura), `trazer_frente(hwnd)`, `area_captura(sel_id, lista, monitor_principal) -> rect` (pura; rect par em w/h).
- [ ] `test_capture_region_fallback`: id inexistente → monitor principal; w/h ímpares arredondados para par; rótulos por ordem de posição.

### Task 4: H.264 Annex-B → quadros + codec string + fila
**Files:** `server/controle/h264.py`, `server/tests/test_h264.py`
**Produces:** `class AnnexBSplitter.feed(bytes) -> list[tuple[bytes, bool]]` (access unit, é_chave; AU delimitada por novo AUD/slice com first_mb=0 — usar `-bsf:v h264_metadata=aud=insert` e cortar no AUD tipo 9), `codec_string(sps_nal) -> "avc1.PPCCLL"`, `class FrameQueue(max=6).push(frame, key)` descartando não-chave quando cheia até próxima chave.
- [ ] Tests com bytes sintéticos: dois AUDs → 1 quadro completo; IDR(tipo 5) marca chave; dados partidos entre chamadas; `codec_string(b'\x67\x42\xc0\x1f...')=="avc1.42c01f"`; `test_sender_drops_delta_when_backlogged`.

### Task 5: Processo de vídeo ffmpeg
**Files:** `server/controle/video.py`, `server/tests/test_video.py`
**Produces:** `PRESETS`, `ffmpeg_args(preset, rect, encoder, jpeg=False) -> list[str]` (gdigrab `-framerate fps -offset_x -offset_y -video_size -draw_mouse 1 -i desktop`, `scale=-2:alt`, h264_amf `-usage lowlatency -bf 0 -g fps*2` ou libx264 `ultrafast zerolatency -bf 0 -g fps*2 -profile:v baseline`; JPEG: `-f image2pipe -c:v mjpeg -q:v 8 -r 2`), `ffmpeg_path()` (ao lado do exe em `sys._MEIPASS` ou PATH), `async class VideoSource(on_frame)` com `start(preset, rect, jpeg)`, `stop()`; testa `h264_amf` na 1ª vez e cai pro `libx264` se sair com erro em <2 s.
- [ ] Tests: args contêm offset/size/fps/bitrate do preset; jpeg usa mjpeg; altura não maior que a área capturada.
- [ ] Verificação manual: rodar `python -m controle.video --teste` grava 3 s em `scratch.h264`, `ffprobe` mostra h264.

### Task 6: Vigia + alertas + healthchecks
**Files:** `server/controle/vigia.py`, `server/controle/alertas.py`, `server/tests/test_vigia.py`, `server/tests/test_alertas.py`
**Produces:** `class Vigia(minutos_parado)` pura: `amostra(agora, janelas: dict[id->(label, thumb_bytes|None)]) -> list[Evento(tipo: "parado"|"voltou"|"fechou"|"abriu", label)]` (diferença média de miniatura 32×18 cinza < 2/255 = igual); `class Limitador(intervalo=600)`: `oferecer(agora, eventos) -> list|None` junta eventos pendentes, libera no máximo 1 envio/10 min; `formatar(eventos) -> str`; `enviar_discord(url, texto)` (aiohttp POST `{"content":…}`); `ping_healthchecks(url)`.
- [ ] Tests: 5 min iguais → "parado" uma vez; muda → "voltou"; janela some → `test_watch_closed_names_window` ("Roblox 2"); dois eventos em 2 min → um envio com os dois após liberar; teste de alerta ignora limitador.

### Task 7: Servidor aiohttp + protocolo
**Files:** `server/controle/servidor.py`, `server/tests/test_servidor.py`
**Produces:** `criar_app(estado, web_dir) -> web.Application`; rotas `/` (estáticos de `web/`), `/ws`. Protocolo JSON cliente→PC: `ping, quality{q}, select{id}, video{on, jpeg}, key{code,down}, mouse_abs{x,y}, mouse_btn{button,down}, click{button}, mouse_rel{dx,dy}, text{s,enter}`. PC→cliente: `hello{janelas, sel, qualidade, ligado}`, `janelas{…}`, `alerta{texto}`, `config{codec, w, h}`. Binário PC→cliente: 1 byte tipo (1=H264 chave, 2=H264 delta, 3=JPEG) + payload. Uma conexão de controle por vez (nova fecha a antiga). `estado.ligado=False` → recusa WS (close 4003) e ignora comandos.
- [ ] Tests (aiohttp test client, backend input falso, vídeo falso): Origin estranho → 403; `key` chega no InputState; desconexão → release_all; segunda conexão fecha a primeira; desligado → 4003.

### Task 8: Bandeja + main + keep-awake + iniciar com Windows
**Files:** `server/controle/bandeja.py`, `server/controle/sistema.py`, `server/main.py`, `server/tests/test_sistema.py`
**Produces:** `sistema.set_autostart(on: bool, exe_path)` / `autostart_ativo()` (HKCU Run "ControleRemotoPC"), `manter_acordado(on)`, `roblox_elevado() -> bool`. Menu: Controle ligado ✔ · Iniciar com o Windows ✔ · Vigia do farm ✔ · Testar alerta · Abrir configuração · Abrir log · Sair. Ícone verde/cinza gerado com Pillow. main: loop asyncio em thread, pystray no principal.
- [ ] Test: autostart com nome de chave falso em HKCU liga/desliga (limpa no fim).
- [ ] Manual: `python server/main.py` abre bandeja; `curl http://127.0.0.1:8765/` 200; `netstat` mostra só 127.0.0.1:8765.

### Task 9: App web — núcleo puro (TDD)
**Files:** `web/js/gestos.js`, `web/js/joystick.js`, `web/js/layout.js`, `web/js/coords.js`, `web/tests/*.test.mjs`, `package.json` (script `test`)
**Produces:** `classificarDoisDedos(p0a,p0b,p1a,p1b) -> "pinca"|"arrastar"|null` (variação de distância >12% → pinça; movimento conjunto >8px com distância estável → arrastar); `joyParaTeclas(dx,dy,zona=0.25) -> Set("KeyW"...)`; `layoutPadrao()`, `carregarLayout(storage)`, `salvarLayout(storage, l)`, `exportar/importar(texto)`; `toqueParaPc(tx,ty, view{zoom,panX,panY}, canvasRect, videoW, videoH) -> {x,y}|null` (0–1, null fora da imagem; considera letterbox).
- [ ] Tests: diagonal ↗ → W+D; dentro da zona morta → vazio; pinça vs arrastar; `touch→pc com zoom 2x deslocado`; layout inválido no storage → padrão.

### Task 10: App web — interface (frontend-design)
**Files:** `web/index.html`, `web/app.css`, `web/js/main.js`, `web/js/conexao.js`, `web/js/video.js`, `web/js/controles.js`, `web/manifest.webmanifest`, `web/sw.js`, `web/icons/*`
**Produces:** tela cheia paisagem; barra (qualidade, janela, modo Controle/Mouse, 🔍, ⌨️, ✏️, ⚙️, status); analógico+PULO+botões configuráveis (apertar/segurar), opacidade, editar arrastando/redimensionando; mira de toque; reconexão com backoff; vídeo pausa quando `visibilitychange` hidden; endereço salvo (`localStorage.servidor`) quando origem não é http(s) do PC; WebCodecs ou JPEG.
- [ ] Verificação: servidor local + navegador do app (viewport mobile paisagem) mostra tela do PC, botões, sem erro no console.

### Task 11: Build do .exe
**Files:** `server/build.ps1`, `server/controle.spec` (ou args), ícone
- [ ] PyInstaller `--onefile --noconsole`, adiciona `web/` e `ffmpeg.exe` (copiado do instalado). Saída `dist/ControleRemotoPC.exe`.
- [ ] Verificação: rodar o exe, bandeja aparece, `/` responde, vídeo flui no navegador local.

### Task 12: Capacitor + workflow iOS + privacidade
**Files:** `package.json` (deps Capacitor), `capacitor.config.json` (appId `io.github.controleremoto.pc`, webDir `web`), `.github/workflows/ios.yml`, `scripts/checar-privacidade.mjs`
- [ ] Workflow: macos-latest, node 20, `npm ci`, `npx cap add ios` (pasta ios não versionada), `npx cap sync ios`, `xcodebuild -project ios/App/App.xcodeproj -scheme App -configuration Release -sdk iphoneos -derivedDataPath build CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO`, montar `Payload/App.app` → `ControleRemoto.ipa`, `upload-artifact`.
- [ ] `checar-privacidade.mjs`: varre arquivos versionados (git ls-files) por `.ts.net`, `%USERNAME%`, `%COMPUTERNAME%`, `C:\Users`, `@gmail`, `discord.com/api/webhooks`, `hc-ping.com/`; sai 1 se achar. Rodar e passar antes do push.

### Task 13: Guia + teste real
**Files:** `docs/GUIA.md`, `README.md`
- [ ] Guia: Tailscale PC/celular + MagicDNS/HTTPS + `tailscale serve --bg 8765`; webhook Discord e healthchecks (integração Discord); PC acordado/desbloqueado; PWA na tela inicial; repo+workflow+baixar .ipa+GBox; Defender só a pasta; limite de minutos macOS.
- [ ] Teste com o dono: Wi-Fi via Tailscale, 4G, mexer no Roblox, alerta. Só declarar funcionando após confirmação.
