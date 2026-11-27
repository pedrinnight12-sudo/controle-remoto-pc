# Controle Remoto do PC pelo celular — Design

_2026-11-27 · status: rascunho para aprovação_

## 1. Intenção (o porquê)
O dono deixa farms rodando no Roblox no PC (scripts de colher/replantar, aimbot de mobs)
e quer, longe de casa, pelo celular:
1. **vigiar** se o farm continua rodando (principal);
2. **mexer de vez em quando**: clicar nos botões pequenos dos painéis do script, andar um pouco, pular;
3. ser **avisado** quando o farm parar ou o Roblox fechar, e quando voltar.

Jogar de verdade é raro. Prioridade: **pouco dado no 4G e pouca bateria**. Atraso médio (~0,3–0,8 s) é aceitável.

## 2. Objetivos
- `.exe` no Windows (sem instalar Python/Node) que transmite a tela e executa teclado/mouse.
- App web (PWA) pro celular, iPhone e Android, + o mesmo app empacotado em `.ipa` (Capacitor, sem assinatura, para o GBox) gerado por GitHub Actions.
- Acesso só pela rede Tailscale, também em casa no Wi-Fi.
- Alerta no Discord (webhook) de farm parado / Roblox fechado / farm voltou.

## 3. Não-objetivos
- Áudio do PC; transferência de arquivo; controle de vários PCs; APK Android (Android usa o PWA).
- Jogar competitivo com latência baixa. Não otimizar além de "atraso médio".
- PIN, login, sessão expirando (o dono pediu explicitamente sem isso).

## 4. Anti-objetivos (falha mesmo que "funcione")
- Qualquer porta exposta na internet ou na rede local (só Tailscale).
- Tecla/botão "presa" no PC depois que o celular perde conexão (personagem andando sozinho).
- Gastar muito dado no 4G no modo economia.
- Repositório público com nome do PC, endereço `.ts.net`, nome de usuário, e-mail ou caminho pessoal.
- Desligar o Defender inteiro (só exceção de um arquivo/pasta, se precisar).

## 5. Restrições e ambiente
- Windows 10 Pro. GPU **AMD Radeon RX 6600** (encoder `h264_amf`). Também existe um adaptador virtual "StarDesk Virtual Display": a captura precisa escolher o monitor certo.
- FFmpeg 9.0 (gyan.dev full) instalado, com `ddagrab` e `h264_amf`/`libx264`. O `.exe` leva um `ffmpeg.exe` junto (não depende do instalado).
- Python 3.12 instalado (só para buildar). Sem Mac: iOS só via GitHub Actions `macos-latest`.
- Pasta do projeto: `C:\Projetos\controle-remoto-pc` (fora da pasta de vídeo).
- Repositório GitHub **público** (macOS grátis ilimitado em repo público; em privado o minuto de macOS conta 10×: 2.000 min grátis ≈ 200 min macOS ≈ ~20 builds/mês).

## 6. Abordagens consideradas
| | Servidor | Prós | Contras |
|---|---|---|---|
| **1 (escolhida)** | Python + PyInstaller, FFmpeg embutido | Python já instalado; bandeja (pystray), SendInput via ctypes, simples | .exe ~60 MB; Defender às vezes desconfia de PyInstaller |
| 2 | Node em executável único | Node instalado | bandeja e SendInput exigem módulos nativos/gambiarras; frágil |
| 3 | C#/.NET | mais nativo | SDK não instalado (ferramenta nova) |

Vídeo: **H.264 por WebSocket + WebCodecs** (escolhido pelo dono) em vez de JPEG em sequência (~5× mais dados) ou WebRTC (pilha pesada dentro do .exe). HTTPS via **`tailscale serve`** (certificado grátis, só a tailnet acessa) — necessário porque WebCodecs exige contexto seguro.

## 7. Arquitetura
```
Celular (PWA no Safari/Chrome  ou  app .ipa Capacitor)
   │  https/wss  https://<pc>.<tailnet>.ts.net   (só aparelhos da conta Tailscale)
   ▼
tailscale serve  ──►  127.0.0.1:8765  (servidor do .exe; NÃO escuta em outra interface)
                         ├─ GET /           → arquivos do app web (PWA)
                         ├─ WS  /ws         → vídeo (binário) + comandos/estado (JSON)
                         ├─ ffmpeg ddagrab → h264_amf (fallback libx264) → stdout Annex-B
                         ├─ SendInput (teclado por scan code, mouse abs/rel)
                         ├─ vigia (tela parada / Roblox fechado) → webhook Discord
                         └─ ícone na bandeja
```

### 7.1 Vídeo
- FFmpeg roda **só enquanto há um celular conectado** (economiza PC e não grava nada).
- Captura `ddagrab` do monitor configurado → escala → H.264 baixa latência (`h264_amf` usage lowlatency; se falhar, `libx264 -preset ultrafast -tune zerolatency`), sem B-frames, GOP curto, Annex-B no stdout.
- O servidor separa o fluxo em quadros (access units) e manda cada um como mensagem binária no WebSocket, marcando quadro-chave. Celular novo / troca de qualidade → reinicia o FFmpeg para começar num quadro-chave.
- Se a rede estiver lenta (fila de envio cheia), descarta quadros não-chave até o próximo quadro-chave (evita atraso acumulando).
- Celular: `VideoDecoder` (WebCodecs) → `<canvas>`.
- **Plano C** se o aparelho não tiver WebCodecs: modo foto (JPEG pequeno, 1–2 fps). Mostrar um aviso discreto.

Presets (valores iniciais, ajustáveis no teste):
| Qualidade | Resolução (altura) | FPS | Bitrate alvo | Dado estimado |
|---|---|---|---|---|
| Economia | 480p | 5 | ~250 kbps | ~110 MB/h |
| Normal | 720p | 15 | ~900 kbps | ~400 MB/h |
| Alta | 1080p | 30 | ~2,5 Mbps | ~1,1 GB/h |
Economia é o padrão. A escolha fica salva no celular.

### 7.2 Comandos (celular → PC), JSON no mesmo WebSocket
- `key {code, down}` (códigos tipo `KeyW`, `Space`, `Digit1`, `KeyE`…) → SendInput com **scan code** (Roblox aceita).
- `mouse_abs {x, y}` normalizado 0–1 dentro da imagem → posição no monitor capturado.
- `mouse_btn {button: left|right, down}` e `click {button}`.
- `mouse_rel {dx, dy}` (câmera).
- `ping` a cada 1 s. **Sem ping por 3 s, ou desconexão → solta todas as teclas e botões apertados.** Mesmo ao desligar pela bandeja.
- Um controlador por vez: conexão nova substitui a antiga.
- O servidor só aceita comandos quando "Controle ligado" na bandeja.

### 7.3 App do celular (PWA)
Tela cheia, paisagem, imagem do PC ao fundo, controles por cima. Barra fina no topo (some sozinha): qualidade · modo (Controle / Mouse) · 🔍 · ✏️ editar · ⚙️ · indicador de conexão e de alerta.

**Gestos:**
- Pinça (dedos se afastando/aproximando) → zoom **só na imagem do celular**, centrado entre os dedos.
- Dois dedos andando juntos → segura botão direito + move o mouse relativo (girar câmera); solta ao tirar os dedos.
- 🔍 travado → dois dedos só fazem zoom/arrastar a imagem (nunca giram a câmera).
- Modo **Mouse**: toque = move o cursor até o ponto e clica esquerdo (considerando o zoom); toque longo = clique direito; um dedo arrastando = segurar e arrastar. Uma lupa/mira mostra onde vai clicar.
- Modo **Controle**: analógico → W A S D (8 direções, zona morta), botão PULO (Espaço), botões configuráveis. Toque fora dos controles = clique (também, como no modo Mouse).

**Botões configuráveis:** tecla (E, F, 1–9…), clique esquerdo/direito, e tipo **apertar** ou **segurar (liga/desliga)**. Opacidade (slider), tamanho e posição editáveis no modo ✏️ (arrastar/redimensionar). Salvos no aparelho (`localStorage`), com exportar/importar texto. Botões grandes por padrão.

**Conexão:** "abriu, já conecta". O PWA usa o próprio endereço de onde abriu. No `.ipa`, na primeira vez pede o endereço `https://….ts.net` (fica salvo no aparelho, **nunca no código**). Reconecta sozinho.

**Bateria:** sem vídeo quando o app vai pro fundo (fecha o vídeo e reabre ao voltar); economia em 5 fps por padrão.

### 7.4 Vigia + alerta Discord
- Roda no PC sempre que o .exe está aberto (independente de celular conectado). Pode ser desligado na bandeja.
- A cada ~10 s: miniatura cinza da tela (pequena) comparada com a anterior; e checa se `RobloxPlayerBeta.exe` está aberto.
- Estados: `RODANDO` → `PARADO` (tela praticamente igual por **5 min**, ajustável) ou `ROBLOX FECHOU` → `VOLTOU` (tela mudou de novo / Roblox reabriu).
- No máximo **1 alerta a cada 10 min**. Se uma mudança cair dentro da janela, ao abrir a janela manda só o estado mais recente, se diferente do último enviado.
- Webhook do Discord em arquivo de configuração no PC. O dono cola o link ele mesmo (não pelo chat).
- Bandeja: **Testar alerta** (ignora o limite de 10 min).
- Se o celular estiver conectado, o alerta também aparece como faixa no app.

### 7.5 Bandeja do Windows
Ícone verde (ligado) / cinza (desligado). Menu:
- **Controle ligado** ✔ (desmarcar = derruba conexões, para o FFmpeg, solta teclas, recusa novas)
- **Iniciar com o Windows** ✔ (chave `HKCU\...\Run`, sem admin)
- Monitor capturado ▸ (lista; padrão = principal real, ignorando o adaptador virtual se possível)
- Vigia do farm ✔ · Testar alerta
- Abrir configuração (abre o `config.json` no Bloco de Notas)
- Sair

Config em `%APPDATA%\ControleRemotoPC\config.json` (porta, monitor, webhook, minutos do vigia). Log em `%APPDATA%\ControleRemotoPC\log.txt`.

## 8. Segurança
- Servidor escuta **só em 127.0.0.1**. Quem chega de fora é o `tailscale serve` (HTTPS), que só aparelhos da conta Tailscale do dono acessam. Nenhuma porta no roteador, nenhum Funnel.
- Checagem extra: aceitar WebSocket só com `Origin` do próprio endereço ou `capacitor://localhost`.
- Sem PIN/sessão (decisão do dono). Implicação aceita: qualquer aparelho da tailnet dele controla o PC.
- Botão de desligar na bandeja + soltar tudo ao desconectar.

## 9. App iPhone (.ipa)
- Capacitor (iOS) embrulha os mesmos arquivos web do PWA (uma base só, pasta `web/`).
- Workflow GitHub Actions (`macos-latest`, `workflow_dispatch` + tag `v*`): `npm ci` → `npx cap sync ios` → `xcodebuild` com `CODE_SIGNING_ALLOWED=NO` → `Payload/App.app` zipado como `.ipa` → artefato para baixar. GBox assina e instala.
- Risco: WebCodecs dentro do app (WKWebView) — esperado em iOS 16.4+; se não houver, o app cai no plano C (fotos).

## 10. Higiene do repositório público
- Script `scripts/checar-privacidade` roda antes de todo push e falha se achar: `.ts.net`, nome de usuário/PC do Windows, `C:\Users`, e-mail, links de webhook. Rodar antes do primeiro push (pedido do dono) e mostrar o resultado.
- `config.json`, logs e builds no `.gitignore`.

## 11. Testes
- Python (pytest): mapa tecla→scan code, separação de quadros H.264, máquina de estados do vigia + limite de 10 min, "soltar tudo" no timeout, checagem de Origin.
- JS (`node --test`): classificador de gestos (pinça × arrastar dois dedos), analógico→WASD, conversão de toque com zoom → coordenada do PC, salvar/carregar layout.
- Manual (no PC do dono): render real do vídeo, Wi-Fi via Tailscale, 4G via Tailscale, mexer o personagem no Roblox, clicar num botão de painel de script, alerta no Discord. **Só dizer que funciona depois que o dono confirmar.**

## 12. Guias a entregar (passo a passo, PT-BR)
Tailscale (PC + iPhone/Android, ligar MagicDNS + HTTPS no painel, `tailscale serve`); webhook do Discord; criar repo e rodar o workflow; baixar o `.ipa` e instalar no GBox; adicionar o PWA à tela inicial; liberar só a pasta do .exe no Defender (se bloquear).

## 12b. Decisões tomadas na revisão (calls do Claude, corrigíveis)
- **"Controle ligado" começa LIGADO** ao abrir/iniciar com o Windows (o dono pediu "abriu o app, já conecta"; o desligar é manual na bandeja).
- **Admin:** o Roblox normalmente roda sem admin, então o .exe também. Se o .exe detectar que a janela do Roblox está elevada (e o SendInput não vai chegar), mostra aviso na bandeja e oferece "iniciar com o Windows como admin" via Tarefa Agendada em vez da chave Run.
- **Digitar texto:** botão ⌨️ na barra abre o teclado do celular; o texto vai como Unicode (SendInput KEYEVENTF_UNICODE) + Enter opcional. Serve pra números/nomes nos painéis e chat.

## 12c. Respostas do dono (2026-11-27) e decisões finais
O dono pediu: "decida sozinho o mais simples que funcione e anote". Portanto:
- **Captura por janela do Roblox, não por monitor.** O servidor lista as janelas de `RobloxPlayerBeta.exe` (EnumWindows + PID). A captura é `gdigrab` da área de trabalho inteira (todas as telas, físicas e StarDesk) recortada no retângulo da janela escolhida (`offset_x/offset_y/video_size`). Isso funciona em qualquer monitor sem mapear índices do DXGI. Se aparecer preto no teste, a reserva é `ddagrab` no monitor que contém a janela. Sem janela do Roblox, captura o monitor principal.
- **Vários Roblox:** o app tem um **seletor de janela** ("Roblox 1", "Roblox 2"… ordem por posição, com PID). Comandos vão para a janela escolhida: antes do input, o servidor traz a janela para frente (SetForegroundWindow com o truque da tecla Alt). O mouse absoluto é relativo ao retângulo da janela.
- **Vigia por janela:** miniatura de cada janela do Roblox (Pillow `ImageGrab`, `all_screens=True`). O alerta diz qual parou, voltou ou fechou ("Roblox 2 (PID 1234) parado há 5 min"). Limite de 1 alerta a cada 10 min, **global**: dentro da janela, junta as mudanças num alerta só.
- **PC caiu:** heartbeat para o **healthchecks.io**. O .exe faz um GET na URL do check a cada 60 s. Se parar, o healthchecks avisa no Discord pela integração dele. A URL fica no `config.json` (vazia = desligado).
- **PC acordado:** enquanto o .exe roda, `SetThreadExecutionState(ES_CONTINUOUS|ES_SYSTEM_REQUIRED|ES_DISPLAY_REQUIRED)` impede suspensão e apagão de tela. O guia explica: não bloquear ao sair (Win+L proibido), desligar "exigir entrada ao acordar", proteção de tela sem bloqueio, e **não desligar o monitor no botão físico** (o Windows pode remover a tela). Para economizar, baixar o brilho.
- Itens 12b mantidos.

## 13. Deixado para quem constrói
Estrutura de pastas e nomes de módulos; bibliotecas Python exatas (aiohttp já instalado; pystray/Pillow/psutil via pip só para build); visual do app (seguir frontend-design: legível por cima do jogo, botões grandes); limiar exato de "tela igual"; detalhes do workflow (versão do Xcode/Node).
