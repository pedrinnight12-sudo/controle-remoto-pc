# Controle Remoto do PC

Veja e controle a tela do PC pelo celular (feito para vigiar farms no Roblox) pela rede **Tailscale**.

- **PC (Windows):** `ControleRemotoPC.exe`, com ícone na bandeja. Transmite a janela do Roblox em H.264 (FFmpeg + placa de vídeo)
  e aperta teclas e mouse com SendInput. Também tem vigia de "farm parado" com alerta no Discord e heartbeat no healthchecks.io.
- **Celular:** PWA (iPhone e Android) e app iOS (Capacitor). Tem analógico WASD, pulo, botões configuráveis, toque = mouse,
  zoom com pinça e câmera com dois dedos.
- **Segurança:** o servidor escuta só em `127.0.0.1`. O acesso é só pelo `tailscale serve` (HTTPS, só os aparelhos da sua conta).

Passo a passo completo: **[docs/GUIA.md](docs/GUIA.md)**.

```
server/   servidor Python (aiohttp, ffmpeg, SendInput, bandeja) + testes (pytest)
web/      app do celular (JS puro, WebCodecs) + testes (node --test)
ios/      projeto Capacitor iOS
.github/  workflow que gera o .ipa sem assinatura
```
