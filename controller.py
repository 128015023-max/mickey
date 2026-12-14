"""Turns messages from the phone into real mouse and keyboard actions (via pynput).
The pynput objects can be swapped for fakes, which is how the tests run without a screen."""

BUTTONS = ("left", "right", "middle")
KEYS = {  # name sent by the phone -> attribute of pynput's Key
    "enter": "enter", "backspace": "backspace", "esc": "esc", "tab": "tab", "space": "space",
    "up": "up", "down": "down", "left": "left", "right": "right", "delete": "delete",
    "home": "home", "end": "end", "pageup": "page_up", "pagedown": "page_down",
    "volup": "media_volume_up", "voldown": "media_volume_down", "mute": "media_volume_mute",
    "playpause": "media_play_pause", "next": "media_next", "prev": "media_previous",
}
MAX_MOVE, MAX_SCROLL, MAX_TEXT = 3000, 200, 2000


def num(v, limit=MAX_MOVE):
    """Safe number from untrusted input: anything odd becomes 0, big values are clamped."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or abs(v) == float("inf"):
        return 0.0
    return max(-limit, min(limit, float(v)))


class Controller:
    def __init__(self, mouse=None, keyboard=None, Key=None, Button=None):
        if mouse is None:
            from pynput.keyboard import Controller as KeyboardController, Key as PKey
            from pynput.mouse import Button as PButton, Controller as MouseController
            mouse, keyboard, Key, Button = MouseController(), KeyboardController(), PKey, PButton
        self.mouse, self.kb, self.Key, self.Button = mouse, keyboard, Key, Button
        self._rx = self._ry = self._sy = 0.0  # fractions left over, so slow finger movement is not lost

    def handle(self, msg):
        """Apply one message from the phone. Returns True if it was understood."""
        if not isinstance(msg, dict):
            return False
        t = msg.get("t")
        try:
            if t == "move":
                self._rx += num(msg.get("dx")); self._ry += num(msg.get("dy"))
                ix, iy = int(self._rx), int(self._ry)
                self._rx -= ix; self._ry -= iy
                if ix or iy:
                    self.mouse.move(ix, iy)
            elif t == "scroll":  # dy > 0 means scroll down
                self._sy += num(msg.get("dy"), MAX_SCROLL)
                n = int(self._sy); self._sy -= n
                if n:
                    self.mouse.scroll(0, -n)
            elif t in ("click", "down", "up"):
                name = msg.get("b")
                if name not in BUTTONS:
                    return False
                button = getattr(self.Button, name)
                if t == "click":
                    self.mouse.click(button, max(1, min(3, int(num(msg.get("n", 1), 3)))))
                elif t == "down":
                    self.mouse.press(button)
                else:
                    self.mouse.release(button)
            elif t == "text":
                s = msg.get("s")
                if not isinstance(s, str) or not s:
                    return False
                self.kb.type(s[:MAX_TEXT])
            elif t == "key":
                k = msg.get("k")
                attr = KEYS.get(k) if isinstance(k, str) else None
                if not attr:
                    return False
                key = getattr(self.Key, attr)
                self.kb.press(key); self.kb.release(key)
            else:
                return False
        except AttributeError:  # e.g. a media key this operating system does not have
            return False
        return True
