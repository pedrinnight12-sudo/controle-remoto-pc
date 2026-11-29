# Guia — Controle Remoto do PC pelo celular

Você abre o app no celular e vê a tela do PC, com um controle por cima, de qualquer lugar.
A conexão passa **só pelo Tailscale**: nada fica aberto na internet e não precisa mexer no roteador.

```
Celular ──(Tailscale, criptografado)──► tailscale serve (HTTPS) ──► ControleRemotoPC.exe (só no próprio PC)
```

**Por que o vídeo é leve:** o PC captura só a janela do Roblox e a placa de vídeo (AMD) comprime em H.264, o mesmo formato
do YouTube. O celular decodifica com o próprio chip de vídeo (WebCodecs). No modo **Economia**
(480p, 5 quadros por segundo) gasta cerca de **110 MB por hora** no 4G. Atraso esperado: 0,3 a 0,8 s.

---

## 1. Programa no PC

1. A pasta pronta é `dist\ControleRemotoPC\`. Pode mover para onde quiser, mas mantenha a pasta inteira junta
   (o `ffmpeg.exe` precisa ficar ao lado do `.exe`).
2. Abra `ControleRemotoPC.exe`. Aparece um **controle verde** perto do relógio (se não aparecer, clique na setinha ^).
3. Clique com o botão direito no ícone e veja o menu:
   - **Controle ligado:** desmarque para bloquear o celular na hora. O ícone fica cinza.
   - **Iniciar com o Windows:** marque para abrir sozinho ao ligar o PC.
   - **Vigia do farm / Testar alerta:** veja a seção 6.
   - **Abrir configuração / Abrir log**.

> Se o Windows Defender bloquear: siga a seção 8 (libera **só essa pasta**).

## 2. Tailscale no PC

1. Instale: https://tailscale.com/download/windows. Ou, no PowerShell:
   ```powershell
   winget install Tailscale.Tailscale
   ```
2. Abra o Tailscale (ícone perto do relógio) → **Log in** → entre com Google, Microsoft ou GitHub. Use sempre a **mesma conta**.
3. No navegador, abra https://login.tailscale.com/admin/dns e:
   - deixe **MagicDNS** ligado;
   - em **HTTPS Certificates**, clique em **Enable HTTPS**.
4. No PowerShell, rode **uma vez** (fica valendo mesmo depois de reiniciar):
   ```powershell
   tailscale serve --bg 8765
   ```
5. Veja o endereço do seu PC:
   ```powershell
   tailscale serve status
   ```
   Vai aparecer algo como `https://seu-pc.xxxx.ts.net`. **Esse é o endereço do app.** Só aparelhos da sua conta Tailscale conseguem abrir.

## 3. Tailscale no celular

- **iPhone:** App Store → "Tailscale" → abrir → entrar com a **mesma conta** → permitir a VPN.
- **Android:** Play Store → "Tailscale" → mesma conta → permitir a VPN.

Deixe o Tailscale **ligado** no celular quando for usar o controle (no Wi-Fi ou no 4G, tanto faz).

## 4. App no celular

### Opção A: web (PWA), funciona em iPhone e Android
1. Com o Tailscale ligado, abra no **Safari** (iPhone) ou no **Chrome** (Android) o endereço do passo 2.5.
2. iPhone: botão **Compartilhar** → **Adicionar à Tela de Início**. Android: menu ⋮ → **Instalar app**.
3. Abra pelo ícone novo "Controle PC". Ele já conecta.

### Opção B: app de iPhone (.ipa) pelo GBox
1. **Criar o repositório** (uma vez): em https://github.com/new, crie um repositório **público** (por exemplo `controle-remoto-pc`) sem README.
2. **Enviar o código** (eu já fiz, se você me pediu). No PowerShell, dentro da pasta do projeto:
   ```powershell
   node scripts/checar-privacidade.mjs
   ```
   Esse comando confere se não vai nenhum dado pessoal. Depois:
   ```powershell
   git remote add origin https://github.com/SEU-USUARIO/controle-remoto-pc.git
   ```
   ```powershell
   git push -u origin main
   ```
3. **Rodar o workflow:** no GitHub, aba **Actions** → **App iPhone (.ipa)** → **Run workflow** → **Run workflow**. Leva uns 5 a 10 minutos.
4. **Baixar (mais fácil):** no iPhone, abra pelo Safari `https://github.com/SEU-USUARIO/controle-remoto-pc/releases/download/ipa-latest/ControleRemoto.ipa`. Vem o `.ipa` direto, sem zip e sem login (fica em Arquivos → Downloads).
   **Ou** clique na execução que terminou (✅) → lá embaixo, em **Artifacts**, baixe **ControleRemoto-ipa** (vem um .zip).
   Abra o zip e pegue o `ControleRemoto.ipa`.
5. **Instalar no GBox:** passe o `.ipa` pro iPhone (AirDrop não dá sem Mac, então use iCloud Drive, Google Drive, Telegram ou o
   próprio navegador do iPhone baixando do GitHub). No GBox: **importar/adicionar app** → escolher o `.ipa` → **assinar e instalar**.
6. Na primeira vez, o app pede o **endereço do PC** (o `https://….ts.net`). Ele fica salvo no celular.

**Minutos grátis do GitHub:** repositório **público** usa o runner de macOS **de graça e sem limite**. Num repositório
**privado**, cada minuto de macOS conta como **10**: os 2.000 minutos grátis por mês viram uns 200 minutos de macOS, cerca de 20 builds.
Se um dia precisar de privado, a alternativa é o **Codemagic** (plano grátis com minutos de macOS por mês) ou deixar o repo
público só para gerar e depois privar.

> O PWA (opção A) continua funcionando como plano B, mesmo sem o .ipa.

## 5. Como usar

| Gesto | O que faz no PC |
|---|---|
| Toque na tela | clique esquerdo naquele ponto (aparece uma mira verde) |
| Toque longo | clique direito |
| Arrastar com 1 dedo | segurar o clique e arrastar |
| **Pinça** (abrir/fechar 2 dedos) | **zoom só no celular**, pra acertar botão pequeno. `1×` volta ao normal |
| 2 dedos andando juntos | segurar o botão direito e **girar a câmera** |
| 🔍 ligado | 2 dedos **só** dão zoom ou arrastam a imagem (nunca giram a câmera) |
| Analógico | W A S D |
| PULO | Espaço |
| ⌨️ | digitar texto ou números no PC (painéis, chat) |

Na barra de cima (some sozinha; toque no ▾ para voltar):
- seletor de **janela do Roblox** (se tiver mais de um aberto);
- qualidade: **Economia / Normal / Alta**;
- modo: **🎮 Controle** (mostra os botões) ou **🖱️ Mouse** (esconde os botões e deixa a tela livre);
- ✏️ **editar**: arraste os botões pra onde quiser; toque num botão pra trocar a tecla (E, F, 1–9, clique esquerdo/direito…),
  o tipo (**apertar** ou **segurar**, que liga e desliga) e o tamanho. Use **+ Botão** para criar mais;
- ⚙️: transparência dos botões, sensibilidade da câmera, copiar/colar o layout.

Tudo fica salvo no celular. Se o sinal cair, o PC **solta todas as teclas** em até 3 s, então o personagem não sai andando sozinho.

## 6. Alertas no Discord (farm parado, Roblox fechou ou voltou)

O PC confere a cada 10 s cada janela do Roblox:
- **parado:** a tela ficou igual por 5 min;
- **fechou:** a janela sumiu;
- **voltou:** voltou a se mexer.

Manda **no máximo 1 alerta a cada 10 min**. Se acontecer mais de uma coisa nesse tempo, junta tudo numa mensagem só.

1. No Discord: **seu servidor → Configurações do servidor → Integrações → Webhooks → Novo webhook** → escolha o canal → **Copiar URL**.
2. No PC: ícone da bandeja → **Abrir configuração**. Abre o `config.json` no Bloco de Notas.
3. Cole o link entre as aspas de `"webhook_url": ""` → salve (Ctrl+S).
4. Ícone da bandeja → **Testar alerta**. Tem que chegar uma mensagem no canal.

Outras opções no mesmo arquivo:
- `"minutos_parado": 5`: depois de quanto tempo parado ele avisa;
- `"vigia": true`: liga ou desliga o vigia.

### PC inteiro caiu (queda de luz, internet, Windows reiniciou)
O vigia roda no próprio PC, então se o PC cair ele não consegue avisar. Pra isso existe o **healthchecks.io** (grátis):
1. Crie uma conta em https://healthchecks.io → **Add Check**. Configure **Period 2 minutes** e **Grace 3 minutes**.
2. No check, vá em **Integrations → Discord** e conecte o seu canal.
3. Copie o **Ping URL** do check (começa com `https://hc-ping.com/`) e cole em `"healthchecks_url": ""` no `config.json`.

O programa "dá sinal de vida" a cada 60 s. Se parar, o healthchecks avisa no Discord.

## 7. Deixar o PC pronto para ficar sozinho

O programa já impede o PC de **suspender** e de **apagar a tela** enquanto está aberto. Além disso:
- **Não bloqueie o PC** (nada de Win+L) e não use proteção de tela com senha. Com o Windows bloqueado, a tela não é
  capturada e as teclas não chegam no jogo.
- **Configurações → Contas → Opções de entrada → "Exigir entrada"** → **Nunca**.
- **Configurações → Sistema → Energia** → **Suspender: Nunca**.
- **Não desligue o monitor no botão.** Em alguns monitores o Windows "perde" a tela. Para economizar, baixe o brilho.
- O Roblox pode ficar em qualquer monitor, inclusive na tela virtual do StarDesk: o programa acha a janela sozinho.

## 8. Se o Windows Defender bloquear (libera só esta pasta)

1. **Segurança do Windows → Proteção contra vírus e ameaças → Gerenciar configurações**.
2. Desça até **Exclusões → Adicionar ou remover exclusões → Adicionar uma exclusão → Pasta**.
3. Escolha **só** a pasta `ControleRemotoPC` (a que tem o `.exe`).

Nunca desligue o Defender inteiro. Programas feitos em Python às vezes levam falso alarme. A exclusão vale só para essa pasta.

## 9. Problemas comuns

| Sintoma | O que fazer |
|---|---|
| "Sem conexão com o PC" | Tailscale ligado no celular **e** no PC? O `.exe` está aberto (ícone verde)? |
| "Controle DESLIGADO no PC" | Ícone da bandeja → marque **Controle ligado** |
| Endereço não abre | Rode `tailscale serve status` no PC. Se estiver vazio, rode de novo `tailscale serve --bg 8765` |
| Tecla não chega no jogo | O Roblox está como administrador? O programa avisa. Abra o Roblox normal |
| Imagem preta | Windows bloqueado ou monitor desligado (ver seção 7) |
| "Usando modo foto" | O celular não decodifica H.264 ali. Funciona, mas mais lento. Atualize o iOS (16.4 ou mais novo) |
| Gasta muito dado | Use **Economia** |

## 10. Para desenvolvedor
- Testes: `cd server; python -m pytest -q` e `npm test`.
- Gerar o `.exe`: `powershell -ExecutionPolicy Bypass -File server\build.ps1`.
- Antes de todo push: `node scripts/checar-privacidade.mjs`.
