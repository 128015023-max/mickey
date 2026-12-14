#!/usr/bin/env python3
"""Mickey: use your phone as a touchpad for this computer.

Run this on the computer. It serves the touchpad page on your local Wi-Fi and moves the real
mouse when your phone sends gestures. A random token in the link keeps other people on the
same network out.
"""
import argparse
import hmac
import json
import secrets
import socket
from pathlib import Path

from aiohttp import WSMsgType, web

from controller import Controller

WEB = Path(__file__).parent / "web"


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no data is sent; this just picks the right network interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def make_app(controller, token):
    async def index(request):
        return web.FileResponse(WEB / "index.html", headers={"Cache-Control": "no-store"})

    async def ws_handler(request):
        given = request.query.get("t", "")
        if not hmac.compare_digest(given.encode(), token.encode()):
            raise web.HTTPForbidden(text="Bad token. Scan the QR code shown on the computer.")
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=64 * 1024)
        await ws.prepare(request)
        await ws.send_json({"t": "ready"})
        try:
            async for m in ws:
                if m.type == WSMsgType.TEXT:
                    try:
                        controller.handle(json.loads(m.data))
                    except ValueError:
                        pass
        finally:
            controller.release_all()  # never leave a key or button stuck down if the phone drops
        return ws

    app = web.Application()
    app.add_routes([web.get("/", index), web.get("/ws", ws_handler), web.static("/", WEB)])
    return app


def main():
    p = argparse.ArgumentParser(description="Use your phone as a touchpad.")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--host", default="0.0.0.0", help="0.0.0.0 lets your phone reach it over Wi-Fi")
    a = p.parse_args()
    token = secrets.token_urlsafe(6)
    url = f"http://{lan_ip()}:{a.port}/?t={token}"
    print("\nMickey is running. On your phone (same Wi-Fi), open:\n\n  " + url + "\n")
    try:
        import qrcode
        qr = qrcode.QRCode(border=1); qr.add_data(url); qr.print_ascii(invert=True)
    except ImportError:
        print("(install 'qrcode' to show a QR code here)")
    print("\nPress Ctrl+C to stop. A new link is created every time you start Mickey.\n")
    web.run_app(make_app(Controller(), token), host=a.host, port=a.port, print=None)


if __name__ == "__main__":
    main()
