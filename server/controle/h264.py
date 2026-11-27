"""Corta o fluxo H.264 Annex-B (com AUD) em quadros e controla a fila de envio."""

_SC = b"\x00\x00\x01"


class AnnexBSplitter:
    def __init__(self):
        self.buf = bytearray()
        self.sps: bytes | None = None
        self._inicio = None  # onde começa o quadro atual no buf

    def _nals(self, ate: int):
        """Posições (inicio_com_zeros, inicio_payload, tipo) dos NALs até `ate`."""
        out = []
        pos = self.buf.find(_SC, 0)
        while pos != -1 and pos + 3 < ate:
            ini = pos - 1 if pos > 0 and self.buf[pos - 1] == 0 else pos
            out.append((ini, pos + 3, self.buf[pos + 3] & 0x1F))
            pos = self.buf.find(_SC, pos + 3)
        return out

    def feed(self, dados: bytes) -> list[tuple[bytes, bool]]:
        self.buf += dados
        nals = self._nals(len(self.buf))
        quadros = []
        corte = 0
        inicio_quadro = None
        for idx, (ini, pay, tipo) in enumerate(nals):
            if tipo == 7 and idx + 1 < len(nals):
                self.sps = bytes(self.buf[pay:nals[idx + 1][0]])
            if tipo == 9:
                if inicio_quadro is not None:
                    au = bytes(self.buf[inicio_quadro:ini])
                    if _tem_vcl(au):
                        quadros.append((au, _tem_idr(au)))
                inicio_quadro = ini
                corte = ini
        if inicio_quadro is not None:
            del self.buf[:corte]
        return quadros


def _tipos(au: bytes):
    pos = au.find(_SC)
    while pos != -1 and pos + 3 < len(au):
        yield au[pos + 3] & 0x1F
        pos = au.find(_SC, pos + 3)


def _tem_idr(au: bytes) -> bool:
    return 5 in set(_tipos(au))


def _tem_vcl(au: bytes) -> bool:
    return bool({1, 5} & set(_tipos(au)))


def codec_string(sps: bytes) -> str:
    return "avc1.%02x%02x%02x" % (sps[1], sps[2], sps[3])


class FrameQueue:
    """Fila curta. Se lotar (rede lenta), joga tudo fora e espera o próximo quadro-chave."""

    def __init__(self, maximo: int = 6):
        self.maximo = maximo
        self.itens: list[tuple[bytes, bool]] = []
        self.esperando_chave = True

    def __len__(self):
        return len(self.itens)

    def push(self, quadro: bytes, chave: bool) -> None:
        if chave:
            self.esperando_chave = False
        elif self.esperando_chave:
            return
        if len(self.itens) >= self.maximo:
            self.itens.clear()
            if not chave:
                self.esperando_chave = True
                return
        self.itens.append((quadro, chave))

    def drain(self) -> list[tuple[bytes, bool]]:
        out, self.itens = self.itens, []
        return out
