from controle.video import PRESETS, ffmpeg_args

RECT = (10, 20, 1920, 1016)

def _v(a, flag):
    return a[a.index(flag) + 1]

def test_presets_do_spec():
    assert PRESETS["economia"] == {"altura": 480, "fps": 5, "kbps": 250}
    assert PRESETS["normal"] == {"altura": 720, "fps": 15, "kbps": 900}
    assert PRESETS["alta"] == {"altura": 1080, "fps": 30, "kbps": 2500}

def test_args_gdigrab_recorte_e_taxa():
    a = ffmpeg_args("economia", RECT, "h264_amf")
    assert _v(a, "-f") == "gdigrab"
    assert _v(a, "-offset_x") == "10" and _v(a, "-offset_y") == "20"
    assert _v(a, "-video_size") == "1920x1016"
    assert _v(a, "-framerate") == "5"
    assert _v(a, "-b:v") == "250k"
    assert _v(a, "-c:v") == "h264_amf"
    assert "-bf" in a and _v(a, "-bf") == "0"
    assert _v(a, "-g") == "5"
    assert "scale=-2:480" in _v(a, "-vf")
    assert a[-1] == "-"

def test_libx264_baixa_latencia():
    a = ffmpeg_args("normal", RECT, "libx264")
    assert _v(a, "-preset") == "ultrafast" and _v(a, "-tune") == "zerolatency"
    assert _v(a, "-profile:v") == "baseline"

def test_nao_aumenta_imagem_pequena():
    a = ffmpeg_args("alta", (0, 0, 800, 600), "libx264")
    assert "scale=-2:600" in _v(a, "-vf")

def test_jpeg_modo_foto():
    a = ffmpeg_args("economia", RECT, "h264_amf", jpeg=True)
    assert _v(a, "-c:v") == "mjpeg" and _v(a, "-f") == "image2pipe" or "image2pipe" in a
    assert _v(a, "-framerate") == "2"


def test_jpeg_splitter():
    from controle.video import JpegSplitter
    s = JpegSplitter()
    a = b"\xff\xd8abc\xff\xd9"; b = b"\xff\xd8de\xff\xd9"
    assert s.feed(a + b[:3]) == [a]
    assert s.feed(b[3:]) == [b]


def test_amf_forca_quadro_chave_a_cada_2s():
    a = ffmpeg_args("economia", RECT, "h264_amf")
    assert _v(a, "-forced_idr") == "1"
    assert _v(a, "-force_key_frames") == "expr:gte(t,n_forced*1)"


def test_jpeg_leve():
    a = ffmpeg_args("alta", RECT, "h264_amf", jpeg=True)
    assert "scale=-2:360" in _v(a, "-vf") and _v(a, "-q:v") == "12"


def test_ffmpeg_ao_lado_do_exe(tmp_path, monkeypatch):
    import sys
    from controle import video
    exe = tmp_path / "ControleRemotoPC.exe"; exe.write_bytes(b"")
    (tmp_path / "ffmpeg.exe").write_bytes(b"")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    assert video.ffmpeg_path() == str(tmp_path / "ffmpeg.exe")


def test_so_troca_encoder_quando_erro_e_do_encoder():
    from controle.video import falha_de_encoder
    assert falha_de_encoder("[h264_amf @ 0x1] AMF failed to initialise") is True
    assert falha_de_encoder("Error while opening encoder for output stream") is True
    assert falha_de_encoder("[gdigrab @ 0x1] Capture area out of screen") is False


async def test_start_concorrente_nao_vaza_ffmpeg(monkeypatch):
    import asyncio
    from controle.video import VideoSource
    vivos = []
    async def falso(self, preset, rect, jpeg):
        vivos.append(1)
        try:
            await asyncio.sleep(100)
        finally:
            vivos.pop()
    monkeypatch.setattr(VideoSource, "_rodar", falso)
    v = VideoSource(lambda *a: None, lambda *a: None)
    await asyncio.gather(v.start("economia", (0, 0, 10, 10)), v.start("normal", (0, 0, 10, 10)))
    await asyncio.sleep(0.05)
    assert len(vivos) == 1
    await v.stop()
    await asyncio.sleep(0.01)
    assert vivos == []


def test_amf_em_baseline_para_celular_nao_segurar_quadros():
    a = ffmpeg_args("alta", RECT, "h264_amf")
    assert _v(a, "-profile:v") == "constrained_baseline"


def test_preset_ultra_60fps():
    assert PRESETS["ultra"] == {"altura": 720, "fps": 60, "kbps": 5000}
