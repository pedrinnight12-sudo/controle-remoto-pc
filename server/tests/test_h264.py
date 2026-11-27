from controle.h264 import AnnexBSplitter, codec_string, FrameQueue

AUD = b"\x00\x00\x00\x01\x09\xf0"
SPS = b"\x00\x00\x00\x01\x67\x42\xc0\x1f\xaa"
PPS = b"\x00\x00\x00\x01\x68\xce"
IDR = b"\x00\x00\x00\x01\x65\x88\x84"
P = b"\x00\x00\x00\x01\x41\x9a\x02"


def test_corta_no_aud_e_marca_chave():
    s = AnnexBSplitter()
    out = s.feed(AUD + SPS + PPS + IDR + AUD + P + AUD)
    assert out == [(AUD + SPS + PPS + IDR, True), (AUD + P, False)]


def test_dados_partidos_entre_chamadas():
    s = AnnexBSplitter()
    dado = AUD + SPS + PPS + IDR + AUD + P + AUD
    out = []
    for i in range(0, len(dado), 3):
        out += s.feed(dado[i:i + 3])
    assert out == [(AUD + SPS + PPS + IDR, True), (AUD + P, False)]


def test_guarda_sps_e_codec():
    s = AnnexBSplitter()
    s.feed(AUD + SPS + PPS + IDR + AUD)
    assert s.sps == b"\x67\x42\xc0\x1f\xaa"
    assert codec_string(s.sps) == "avc1.42c01f"


def test_sender_drops_delta_when_backlogged():
    q = FrameQueue(maximo=3)
    q.push(b"k1", True)
    for i in range(5):
        q.push(b"d%d" % i, False)
    assert len(q) <= 3
    q.push(b"k2", True)
    assert q.drain() == [(b"k2", True)]


def test_fila_cheia_espera_proxima_chave():
    q = FrameQueue(maximo=2)
    q.push(b"k1", True); q.push(b"d1", False); q.push(b"d2", False)  # estoura
    q.push(b"d3", False)  # ainda sem chave: descartado
    assert q.drain() == []
    q.push(b"k2", True); q.push(b"d4", False)
    assert q.drain() == [(b"k2", True), (b"d4", False)]


def test_aud_duplicado_nao_vira_quadro_vazio():
    s = AnnexBSplitter()
    out = s.feed(AUD + AUD + SPS + PPS + IDR + AUD)
    assert out == [(AUD + SPS + PPS + IDR, True)]
