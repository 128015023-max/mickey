import unittest
from types import SimpleNamespace as NS

from aiohttp.test_utils import TestClient, TestServer

from controller import Controller, MAX_MOVE, MAX_TEXT
from mickey import make_app


class FakeMouse:
    def __init__(self): self.log = []
    def move(self, dx, dy): self.log.append(("move", dx, dy))
    def scroll(self, dx, dy): self.log.append(("scroll", dx, dy))
    def click(self, b, n): self.log.append(("click", b, n))
    def press(self, b): self.log.append(("press", b))
    def release(self, b): self.log.append(("release", b))


class FakeKeyboard:
    def __init__(self): self.log = []
    def type(self, s): self.log.append(("type", s))
    def press(self, k): self.log.append(("press", k))
    def release(self, k): self.log.append(("release", k))


def make():
    m, k = FakeMouse(), FakeKeyboard()
    Key = NS(enter="<enter>", media_volume_up="<vol+>", space="<space>", shift="<shift>", ctrl="<ctrl>",
             tab="<tab>", up="<up>", down="<down>", left="<left>", right="<right>", shift_r="<shift_r>")
    # no 'esc': simulates a key this OS lacks
    Button = NS(left="<L>", right="<R>", middle="<M>")
    return Controller(m, k, Key, Button), m, k


class ControllerTests(unittest.TestCase):
    def test_small_moves_are_not_lost(self):
        c, m, _ = make()
        for _ in range(5):
            c.handle({"t": "move", "dx": 0.4, "dy": 0})
        self.assertEqual(m.log, [("move", 1, 0), ("move", 1, 0)])  # 5 x 0.4 = 2 whole pixels

    def test_huge_and_bad_numbers_are_contained(self):
        c, m, _ = make()
        c.handle({"t": "move", "dx": 1e12, "dy": -1e12})
        self.assertEqual(m.log, [("move", MAX_MOVE, -MAX_MOVE)])
        for bad in (float("nan"), float("inf"), "5", None, True, [1]):
            self.assertTrue(c.handle({"t": "move", "dx": bad, "dy": bad}))
        self.assertEqual(len(m.log), 1)

    def test_clicks_and_drag(self):
        c, m, _ = make()
        c.handle({"t": "click", "b": "left"}); c.handle({"t": "click", "b": "right", "n": 2})
        c.handle({"t": "down", "b": "left"}); c.handle({"t": "up", "b": "left"})
        self.assertEqual(m.log, [("click", "<L>", 1), ("click", "<R>", 2), ("press", "<L>"), ("release", "<L>")])
        self.assertFalse(c.handle({"t": "click", "b": "laser"}))

    def test_scroll_direction(self):
        c, m, _ = make()
        c.handle({"t": "scroll", "dy": 3})
        self.assertEqual(m.log, [("scroll", 0, -3)])  # phone says "down", pynput wants a negative number

    def test_text_and_keys(self):
        c, _, k = make()
        c.handle({"t": "text", "s": "hello"}); c.handle({"t": "text", "s": "x" * (MAX_TEXT + 50)})
        self.assertEqual(k.log[0], ("type", "hello")); self.assertEqual(len(k.log[1][1]), MAX_TEXT)
        k.log.clear()
        self.assertTrue(c.handle({"t": "key", "k": "enter"}))
        self.assertEqual(k.log, [("press", "<enter>"), ("release", "<enter>")])
        self.assertFalse(c.handle({"t": "key", "k": "rm -rf"}))   # not on the whitelist
        self.assertFalse(c.handle({"t": "key", "k": ["enter"]}))  # wrong type
        self.assertFalse(c.handle({"t": "key", "k": "esc"}))      # on the list, but this OS has no such key

    def test_garbage_messages(self):
        c, m, k = make()
        for g in (None, 5, "move", [], {}, {"t": "reboot"}, {"t": None}):
            self.assertFalse(c.handle(g))
        self.assertEqual((m.log, k.log), ([], []))


class GamepadTests(unittest.TestCase):
    def test_button_presses_and_releases_its_key(self):
        c, m, k = make()
        c.handle({"t": "pad", "b": "ls_up", "d": 1}); c.handle({"t": "pad", "b": "cross", "d": 1})
        c.handle({"t": "pad", "b": "ls_up", "d": 0}); c.handle({"t": "pad", "b": "cross", "d": 0})
        self.assertEqual(k.log, [("press", "w"), ("press", "<space>"), ("release", "w"), ("release", "<space>")])

    def test_holding_does_not_repeat_and_triggers_are_mouse_buttons(self):
        c, m, k = make()
        for _ in range(3):
            c.handle({"t": "pad", "b": "r2", "d": 1})
        c.handle({"t": "pad", "b": "r2", "d": 0})
        self.assertEqual(m.log, [("press", "<L>"), ("release", "<L>")])
        self.assertEqual(k.log, [])

    def test_emulator_preset_and_switching_releases_held_buttons(self):
        c, m, k = make()
        c.handle({"t": "pad", "b": "ls_left", "d": 1})                 # holds A in the default preset
        self.assertTrue(c.handle({"t": "preset", "p": "arrows"}))
        self.assertEqual(k.log[-1], ("release", "a"))                  # switching lets go first
        c.handle({"t": "pad", "b": "cross", "d": 1}); c.handle({"t": "pad", "b": "cross", "d": 0})
        self.assertEqual(k.log[-2:], [("press", "z"), ("release", "z")])
        self.assertFalse(c.handle({"t": "preset", "p": "nonsense"}))
        self.assertFalse(c.handle({"t": "preset", "p": ["wasd"]}))      # wrong type must not crash

    def test_release_all_and_bad_input(self):
        c, m, k = make()
        c.handle({"t": "pad", "b": "up", "d": 1}); c.handle({"t": "pad", "b": "l2", "d": 1})
        c.handle({"t": "release"})
        self.assertEqual(k.log, [("press", "<up>"), ("release", "<up>")])
        self.assertEqual(m.log, [("press", "<R>"), ("release", "<R>")])
        for bad in ({"t": "pad", "b": "turbo", "d": 1}, {"t": "pad", "b": ["up"], "d": 1}, {"t": "pad", "d": 1}):
            self.assertFalse(c.handle(bad))
        self.assertFalse(c.handle({"t": "pad", "b": "start", "d": 1}))  # this fake OS has no Esc key


class ServerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.ctl, self.mouse, _ = make()
        self.client = TestClient(TestServer(make_app(self.ctl, "secret123")))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()

    async def test_wrong_or_missing_token_is_rejected(self):
        for q in ("/ws", "/ws?t=nope", "/ws?t=secret12"):
            r = await self.client.get(q)
            self.assertEqual(r.status, 403, q)

    async def test_phone_page_is_served(self):
        r = await self.client.get("/")
        self.assertEqual(r.status, 200)
        self.assertIn("Mickey", await r.text())

    async def test_static_files_are_limited_to_the_web_folder(self):
        for path in ("/../controller.py", "/..%2Fcontroller.py", "/%2e%2e/mickey.py"):
            r = await self.client.get(path)
            self.assertIn(r.status, (403, 404), path)

    async def test_phone_dropping_releases_held_keys(self):
        ws = await self.client.ws_connect("/ws?t=secret123")
        await ws.receive_json()
        await ws.send_json({"t": "pad", "b": "r2", "d": 1})
        await ws.close()
        await self.client.close()   # waits for the handler to finish
        self.assertEqual(self.mouse.log, [("press", "<L>"), ("release", "<L>")])

    async def test_good_token_controls_the_mouse(self):
        ws = await self.client.ws_connect("/ws?t=secret123")
        self.assertEqual((await ws.receive_json())["t"], "ready")
        await ws.send_json({"t": "move", "dx": 7, "dy": -2})
        await ws.send_str("this is not json")      # must not crash the connection
        await ws.send_json({"t": "click", "b": "left"})
        await ws.close()
        self.assertEqual(self.mouse.log, [("move", 7, -2), ("click", "<L>", 1)])


if __name__ == "__main__":
    unittest.main()
