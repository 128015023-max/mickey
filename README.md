# Mickey

Use your phone as a wireless touchpad, keyboard and media remote for your computer. It runs on your own Wi-Fi and nothing goes through the internet.

## Why there is a program on the computer
A web page is not allowed to move the real mouse, so Mickey has two small parts:
- mickey.py runs on the computer. It serves the touchpad page and moves the real mouse and keyboard (using pynput).
- web/index.html is the touchpad your phone opens in its browser. No app to install on the phone.

## Run it
1. Install Python 3.9 or newer.
2. In this folder run: pip install -r requirements.txt
3. Run: python mickey.py
4. Scan the QR code (or open the link) on your phone. Both devices must be on the same Wi-Fi.

## Gestures
- One finger: move the pointer
- Tap: left click
- Tap, then touch again and hold while moving: drag
- Two fingers: scroll (swipe up to scroll down, like a phone)
- Two-finger tap: right click. Three-finger tap: middle click
- Left click and Right click buttons can be held to select text or drag
- Keyboard panel: send text, Enter, Backspace, Esc, Tab, arrows, volume, play and pause, next and previous, page up and down
- The speed slider is remembered on your phone

## Security
Every time Mickey starts it makes a new random secret and puts it in the link and the QR code. The connection is refused without it, so other people on the same Wi-Fi cannot control your computer. Stop Mickey with Ctrl+C when you are done. Only use it on networks you trust.

## Good to know
- Windows may ask to allow Python through the firewall. Allow it on private networks.
- macOS: allow your terminal under System Settings, Privacy and Security, Accessibility, so Mickey may control the mouse.
- Linux: needs an X11 session. Wayland blocks programs from moving the mouse.
- Media keys depend on the operating system and may not work everywhere.

## How it works
- The phone sends small JSON messages over a WebSocket (move, click, scroll, text, key).
- The phone batches finger movement once per screen frame to keep it smooth.
- controller.py checks every message (numbers are clamped, only whitelisted keys are accepted) and keeps fractional pixels so slow movement is never lost.
- aiohttp serves the page and the WebSocket.

## Tests
python -m unittest runs 9 tests for the controller (limits, fractions, whitelisted keys, scroll direction) and the server (bad token refused, good token controls the mouse). They use fake mouse and keyboard objects, so they need no screen.

## Files
- mickey.py: server and command line
- controller.py: turns messages into mouse and keyboard actions
- web/index.html: the phone touchpad
- index.html: the project page
- test_mickey.py: tests
- requirements.txt: aiohttp, pynput, qrcode
