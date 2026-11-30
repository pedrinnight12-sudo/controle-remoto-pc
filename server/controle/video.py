"""Processo do FFmpeg: captura a área da janela e entrega quadros H.264 (ou JPEG)."""
import asyncio
import logging
import os
import shutil
import sys
import time
from pathlib import Path

from .h264 import AnnexBSplitter, codec_string

log = logging.getLogger(__name__)

PRESETS = {
    "economia": {"altura": 480, "fps": 5, "kbps": 250},
    "normal": {"altura": 720, "fps": 15, "kbps": 900},
    "alta": {"altura": 1080, "fps": 30, "kbps": 2500},
    "ultra": {"altura": 720, "fps": 60, "kbps": 5000},
}
JPEG_FPS = 2


def ffmpeg_path() -> str:
    candidatos = []
    if getattr(sys, "frozen", False):
        candidatos.append(Path(sys.executable).parent / "ffmpeg.exe")
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    candidatos += [base / "ffmpeg.exe", base / "vendor" / "ffmpeg.exe"]
    for c in candidatos:
        if c.exists():
            return str(c)
    return shutil.which("ffmpeg") or "ffmpeg"


def ffmpeg_args(preset: str, rect, encoder: str, jpeg: bool = False) -> list[str]:
    p = PRESETS.get(preset, PRESETS["economia"])
    l, t, w, h = rect
    altura = min(p["altura"], h)
    altura -= altura % 2
    fps = JPEG_FPS if jpeg else p["fps"]
    a = ["-hide_banner", "-nostdin", "-loglevel", "error", "-f", "gdigrab", "-framerate", str(fps),
         "-offset_x", str(l), "-offset_y", str(t), "-video_size", f"{w}x{h}",
         "-draw_mouse", "1", "-i", "desktop"]
    if jpeg:
        return a + ["-vf", f"scale=-2:{min(altura, 360)}", "-c:v", "mjpeg", "-q:v", "12",
                    "-f", "image2pipe", "-"]
    g = str(p["fps"])  # quadro completo a cada 1 s (se algo se perder, volta rápido)
    br = f'{p["kbps"]}k'
    if encoder == "h264_amf":
        a += ["-vf", f"scale=-2:{altura},format=nv12", "-c:v", "h264_amf", "-usage", "lowlatency",
              "-rc", "cbr", "-b:v", br, "-maxrate", br, "-bufsize", br, "-forced_idr", "1",
              # baseline: sem reordenar quadros, então o iPhone mostra cada quadro na hora
              "-profile:v", "constrained_baseline"]
    else:
        a += ["-vf", f"scale=-2:{altura},format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast",
              "-tune", "zerolatency", "-profile:v", "baseline", "-b:v", br, "-maxrate", br,
              "-bufsize", br]
    return a + ["-bf", "0", "-g", g, "-force_key_frames", "expr:gte(t,n_forced*1)", "-bsf:v", "h264_metadata=aud=insert", "-f", "h264", "-"]


def falha_de_encoder(stderr: str) -> bool:
    s = stderr.lower()
    return "amf" in s or "encoder" in s


class JpegSplitter:
    def __init__(self):
        self.buf = bytearray()

    def feed(self, dados: bytes) -> list[bytes]:
        self.buf += dados
        out = []
        while True:
            ini = self.buf.find(b"\xff\xd8")
            if ini < 0:
                self.buf.clear()
                return out
            fim = self.buf.find(b"\xff\xd9", ini + 2)
            if fim < 0:
                del self.buf[:ini]
                return out
            out.append(bytes(self.buf[ini:fim + 2]))
            del self.buf[:fim + 2]


class VideoSource:
    """on_frame(tipo, dados): tipo 1 = H.264 chave, 2 = H.264 delta, 3 = JPEG.
    on_config(dict): codec/largura/altura quando um novo fluxo começa."""

    ENCODERS = ["h264_amf", "libx264"]

    def __init__(self, on_frame, on_config):
        self.on_frame, self.on_config = on_frame, on_config
        self.proc = None
        self.task = None
        self.encoder_idx = 0
        self.lock = asyncio.Lock()

    async def start(self, preset: str, rect, jpeg: bool = False) -> None:
        async with self.lock:
            await self._parar()
            self.task = asyncio.create_task(self._rodar(preset, rect, jpeg))

    async def stop(self) -> None:
        async with self.lock:
            await self._parar()

    async def _parar(self) -> None:
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except (asyncio.CancelledError, Exception):
                pass
            self.task = None
        await self._matar()

    async def _matar(self):
        if self.proc and self.proc.returncode is None:
            try:
                self.proc.kill()
                await self.proc.wait()
            except ProcessLookupError:
                pass
        self.proc = None

    async def _rodar(self, preset, rect, jpeg):
        while True:
            enc = self.ENCODERS[self.encoder_idx]
            args = [ffmpeg_path()] + ffmpeg_args(preset, rect, enc, jpeg)
            self.proc = await asyncio.create_subprocess_exec(
                *args, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                creationflags=0x08000000 if os.name == "nt" else 0)
            recebeu = await self._ler(jpeg, rect, preset)
            err = (await self.proc.stderr.read()).decode(errors="replace")[-500:]
            await self.proc.wait()
            log.warning("ffmpeg saiu (%s, %s): %s", enc, self.proc.returncode, err.strip())
            if not jpeg and not recebeu and falha_de_encoder(err) \
                    and self.encoder_idx + 1 < len(self.ENCODERS):
                self.encoder_idx += 1
                log.warning("trocando encoder para %s", self.ENCODERS[self.encoder_idx])
                continue
            await asyncio.sleep(1)

    async def _ler(self, jpeg, rect, preset) -> bool:
        recebeu = False
        if jpeg:
            sp = JpegSplitter()
            self.on_config({"jpeg": True})
            while chunk := await self.proc.stdout.read(65536):
                for q in sp.feed(chunk):
                    recebeu = True
                    self.on_frame(3, q)
            return recebeu
        sp = AnnexBSplitter()
        enviado_cfg = False
        while chunk := await self.proc.stdout.read(65536):
            for au, chave in sp.feed(chunk):
                if not enviado_cfg:
                    if not (chave and sp.sps):
                        continue
                    self.on_config({"codec": codec_string(sp.sps), "jpeg": False})
                    enviado_cfg = True
                recebeu = True
                self.on_frame(1 if chave else 2, au)
        return recebeu
