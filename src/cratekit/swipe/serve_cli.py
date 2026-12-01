"""``crate swipe pair``, ``crate swipe phones`` and ``crate swipe serve`` (U993).

``pair`` shows a code of eight digits that a phone exchanges once, within five
minutes, for its token. ``phones`` lists the phones ever paired and, with
``--revoke``, revokes one for good. ``serve`` runs :mod:`cratekit.swipe.service`
on the loopback address until it is stopped, for Tailscale's HTTPS front to
reach; its login item flags (U1008, :mod:`cratekit.swipe.login_item`) write
and remove one launchd agent in the person's own LaunchAgents and its log in
installation state. None of them opens a rekordbox database for writing or
writes anything else outside the swipe module's own store.

Layer: modules.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from typing import Any

from cratekit.cli.output import Envelope, load_config
from cratekit.core.cause import Outcome, refuse
from cratekit.swipe import login_item, phones, service, store
from cratekit.swipe.cli import QUEUE

_ORIGIN = ("swipe", "serve")


def _port(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a port number") from None
    if not 0 <= value <= 65535:
        raise argparse.ArgumentTypeError(f"{value} is not a port from 0 to 65535")
    return value


def build_pair(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe pair``. ``entry`` is the registry row, untyped by layer."""
    parser.set_defaults(_handler=pair)


def build_phones(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe phones``."""
    parser.add_argument("--revoke", metavar="PHONE", default=None,
                        help="revoke this phone for good; it is refused on every route")
    parser.set_defaults(_handler=list_phones)


def build_serve(parser: argparse.ArgumentParser, entry: Any) -> None:
    """Declare ``swipe serve``. It takes a port and no address: it listens on the
    loopback address only."""
    parser.add_argument("--port", type=_port, default=service.DEFAULT_PORT,
                        help=f"the loopback port to listen on, 0 for any free one "
                        f"(default {service.DEFAULT_PORT})")
    item = parser.add_mutually_exclusive_group()
    item.add_argument("--install", action="store_true",
                      help="install a login item that runs this at login and again whenever it "
                      "exits, serving --port, which must not be 0 (macOS)")
    item.add_argument("--uninstall", action="store_true",
                      help="remove the login item (macOS)")
    item.add_argument("--installed", action="store_true",
                      help="say whether the login item is installed, loaded and answering, "
                      "and write nothing (macOS)")
    parser.set_defaults(_handler=serve)


def _say(ctx: Any, line: str) -> None:
    if ctx.progress is not None:
        ctx.progress(line)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def pair(ctx: Any) -> Envelope:
    """A new pairing code; every older code still live is ended."""
    cfg = load_config(_ORIGIN)
    with store.open_store(cfg) as held:
        code, expires = phones.new_code(held, _now())
    shown = f"{code[:4]} {code[4:]}"
    _say(ctx, f"pairing code {shown}, for one phone, until {expires}")
    return ctx.envelope(data={"checks": [], "summary": {"code": code, "expires": expires}})


def list_phones(ctx: Any) -> Envelope:
    """The phones ever paired, a revoked one with when."""
    cfg = load_config(_ORIGIN)
    with store.open_store(cfg) as held:
        if ctx.args.revoke is not None:
            phones.revoke(held, ctx.args.revoke.strip(), _now())
        listed = phones.listed(held)
    return ctx.envelope(data={"queue": QUEUE, "items": [p.to_json() for p in listed],
                              "unresolved": 0})


def run_until_stopped(server: Any) -> None:
    """Serve until interrupted. A seam, so a test can drive the verb to its end."""
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def serve(ctx: Any) -> Envelope:
    """Listen on the loopback address until stopped, or install, remove or read the
    login item that keeps it running (U1008)."""
    args = ctx.args
    if args.install or args.uninstall or args.installed:
        if args.install:
            changed, rows, summary = login_item.install(args.port)
        elif args.uninstall:
            changed, rows, summary = login_item.uninstall()
        else:
            changed, rows, summary = login_item.installed()
        for row in rows:
            _say(ctx, f"{row['title']}: {row['detail']}")
        return ctx.envelope(data={"checks": rows, "summary": {"login_item": summary}},
                            outcome=Outcome.OK if changed else Outcome.NO_OP)
    cfg = load_config(_ORIGIN)
    app = service.App(cfg)
    port = ctx.args.port
    try:
        server = service.make_server(app, port)
    except OSError as exc:
        raise refuse(
            "swipe-serve-unavailable",
            f"port {port} on the loopback address could not be listened on ({exc.strerror}), "
            f"so nothing is served",
            steps=("stop what holds the port, or name another with --port",),
            origin=_ORIGIN, detail={"port": port},
        ) from exc
    bound = server.server_address[1]
    _say(ctx, f"serving the swipe app on http://{service.LOOPBACK}:{bound}/ until stopped")
    try:
        run_until_stopped(server)
    finally:
        server.server_close()
    summary = {"address": service.LOOPBACK, "port": bound, "requests": app.served}
    return ctx.envelope(data={"checks": [], "summary": summary})


__all__ = ["build_pair", "build_phones", "build_serve", "list_phones", "pair", "serve"]
