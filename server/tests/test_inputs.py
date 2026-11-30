from controle.inputs import InputState, PingWatch


class Falso:
    def __init__(self):
        self.ev = []
    def key(self, scan, ext, down): self.ev.append(("key", scan, ext, down))
    def button(self, b, down): self.ev.append(("btn", b, down))
    def move_abs(self, x, y): self.ev.append(("abs", x, y))
    def move_rel(self, dx, dy): self.ev.append(("rel", dx, dy))
    def unicode(self, ch): self.ev.append(("uni", ch))


def test_key_down_repetido_nao_duplica():
    b = Falso(); s = InputState(b)
    s.key("KeyW", True); s.key("KeyW", True)
    assert b.ev == [("key", 0x11, False, True)]
    assert s.pressed == {"KeyW"}


def test_key_up_sem_down_ignorado():
    b = Falso(); s = InputState(b)
    s.key("KeyW", False)
    assert b.ev == []


def test_release_all_solta_tecla_e_botao():
    b = Falso(); s = InputState(b)
    s.key("KeyW", True); s.mouse_btn("right", True)
    b.ev.clear()
    s.release_all()
    assert ("key", 0x11, False, False) in b.ev and ("btn", "right", False) in b.ev
    assert s.pressed == set()


def test_mouse_abs_dentro_do_retangulo():
    b = Falso(); s = InputState(b)
    s.mouse_abs(0.5, 0.5, (100, 200, 800, 600))
    assert b.ev == [("abs", 500, 500)]


def test_mouse_abs_limita_borda():
    b = Falso(); s = InputState(b)
    s.mouse_abs(1.7, -1, (0, 0, 100, 100))
    assert b.ev == [("abs", 99, 0)]


def test_codigo_desconhecido_ignorado():
    b = Falso(); s = InputState(b)
    s.key("Nada", True)
    assert b.ev == [] and s.pressed == set()


def test_botao_invalido_ignorado():
    b = Falso(); s = InputState(b)
    s.mouse_btn("meio-doido", True)
    assert b.ev == []


def test_texto_unicode_e_enter():
    b = Falso(); s = InputState(b)
    s.text("ok", enter=True)
    assert b.ev == [("uni", "o"), ("uni", "k"), ("key", 0x1C, False, True), ("key", 0x1C, False, False)]


def test_watchdog_release_on_timeout():
    b = Falso(); s = InputState(b)
    t = [0.0]
    w = PingWatch(s, timeout=3, clock=lambda: t[0])
    s.key("KeyW", True)
    w.ping()
    t[0] = 2.9; assert w.check() is False; assert "KeyW" in s.pressed
    t[0] = 3.1; assert w.check() is True
    assert s.pressed == set()


def test_tolera_engasgo_de_rede_e_solta_em_ate_5s():
    b = Falso(); s = InputState(b)
    t = [0.0]
    w = PingWatch(s, clock=lambda: t[0])
    s.key("KeyW", True); w.ping()
    t[0] = 3.5
    assert w.check() is False  # Wi-Fi do iPhone engasga ~1-3 s: não solta à toa
    t[0] = 4.1
    assert w.check() is True


def test_roda_do_mouse_limitada():
    b = Falso(); b.wheel = lambda n: b.ev.append(("wheel", n))
    s = InputState(b)
    s.wheel(2); s.wheel(50); s.wheel(0)
    assert b.ev == [("wheel", 2), ("wheel", 10)]
