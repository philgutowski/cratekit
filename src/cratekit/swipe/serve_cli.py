"""``crate swipe pair``, ``crate swipe phones`` and ``crate swipe serve`` (U993).

``pair`` shows a code of eight digits that a phone exchanges once, within five
minutes, for its token. ``phones`` lists the phones ever paired and, with
``--revoke``, revokes one for good. ``serve`` runs :mod:`cratekit.swipe.service`
on the loopback address until it is stopped, for Tailscale's HTTPS front to
reach. None of them opens a rekordbox database for writing or writes anything
outside the swipe module's own store, but ``serve`` with ``swipe.auto_apply`` on,
whose unattended run is ``swipe apply``'s own (U994).

Layer: modules.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from typing import Any

from cratekit.cli.output import Envelope, load_config
from cratekit.core.cause import refuse
from cratekit.swipe import phones, service, store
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


def serve(ctx: Any, *, wiring: Any = None) -> Envelope:
    """Listen on the loopback address until stopped. ``wiring`` is the dispatcher
    :mod:`cratekit.cli.swipe_serve` hands in for the unattended apply (U994)."""
    cfg = load_config(_ORIGIN)
    app = service.App(cfg, wiring=wiring)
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
        if app.runner is not None:
            # An unattended run under way finishes before the service ends (U994).
            app.runner.join()
    summary = {"address": service.LOOPBACK, "port": bound, "requests": app.served}
    return ctx.envelope(data={"checks": [], "summary": summary})


__all__ = ["build_pair", "build_phones", "build_serve", "list_phones", "pair", "serve"]
