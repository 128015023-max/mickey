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
    Key = NS(enter="<enter>", media_volume_up="<vol+>")  # no 'esc': simulates a key this OS lacks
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
