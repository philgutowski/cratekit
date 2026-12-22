"""Paired phones: a short lived code shown on the Mac, exchanged once for a token.

``crate swipe pair`` makes a code of eight digits that lives five minutes and is
spent by the first exchange; a newer code ends every older one. A phone that
sends a live code gets an id minted here and a token, and only the token's
SHA-256 is kept. Every wrong code counts against every live code, and a code
with five wrong tries against it is spent, so a code cannot be guessed in its
lifetime. Making a code removes every older one, used or not, since a newer
code ends them all. A token is compared in constant time against every phone, revoked
ones included, so neither a missing, a wrong nor a revoked token is told apart
by the time it takes. A revoked phone is refused everywhere a token is read.

Both tables live in the answers store (U985) beside the answers, so they take
its state answers: never restored, since a rollback would bring back a phone
revoked since, and empty in a fork, which pairs its own phones.

Layer: modules. It opens no rekordbox database and calls no outside service.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from cratekit.core.cause import refuse
from cratekit.favorites import people as whose
from cratekit.swipe import rules
from cratekit.swipe.store import REVOKED, AnswerStore, keep_waiting_of

_ORIGIN = ("swipe", "phones")

#: How many digits a pairing code has, how long it lives and how many wrong
#: tries spend it.
CODE_DIGITS = 8
CODE_SECONDS = 300
CODE_TRIES = 5


#: What ``phones.landing`` holds for a phone the Mac turned landing approval on for (U1187).
LANDING_ON = "on"

#: The longest label a phone may give itself; a longer one is cut.
NAME_LIMIT = 64

@dataclass(frozen=True, slots=True)
class Phone:
    """One paired phone as listed: never its token, which is not kept."""

    phone: str
    name: str
    paired_at: str
    revoked_at: str | None
    #: ``remove`` or ``mark`` (U1003); a phone paired before caps reads ``mark``.
    cap: str = rules.UNRECORDED_CAP
    #: When the Mac last heard from it (U1011): its latest answer recorded or
    #: card dealt, whichever is later, or None if it never synced.
    last_synced: str | None = None
    #: Whose favourites it makes (U1066), ``phil`` or ``lisa``; ``general`` for a
    #: phone assigned to nobody, a phone paired before people among them.
    person: str = whose.GENERAL
    #: U1187: whether this phone may approve a landing waiting at its gate. Off for
    #: every phone until the Mac turns it on, and no route of the service changes it.
    landing: bool = False

    def to_json(self) -> dict[str, str | bool | None]:
        # ``label``, never ``name``: the human listing shows a ``name`` alone, and
        # the id a revoke needs and whether the phone is revoked would be lost.
        return {"phone": self.phone, "label": self.name, "cap": self.cap,
                "person": self.person, "paired_at": self.paired_at,
                "revoked_at": self.revoked_at, "last_synced": self.last_synced,
                "landing": self.landing}


def stamp(now: datetime) -> str:
    """A fixed width UTC instant, so stored times compare as text."""
    return now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _digest(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def code_of(text: object) -> str | None:
    """A typed code with its spaces and hyphens taken out, or None if it is not
    eight digits."""
    if not isinstance(text, str):
        return None
    plain = "".join(ch for ch in text if ch not in " -")
    if len(plain) != CODE_DIGITS or not all(ch in "0123456789" for ch in plain):
        return None
    return plain


def name_of(text: object) -> str:
    """A phone's label as kept: printable, trimmed, at most ``NAME_LIMIT`` long."""
    if not isinstance(text, str):
        return ""
    shown = "".join(ch for ch in text if not unicodedata.category(ch).startswith("C"))
    return shown.strip()[:NAME_LIMIT]


def _cap(cap: object) -> str:
    if cap not in rules.CAPS:
        raise refuse(
            "swipe-cap-invalid",
            f"a phone's cap is remove or mark, and {cap!r} is neither, so nothing was changed",
            steps=("name remove, to let the phone's dislikes remove, or mark",),
            origin=_ORIGIN, detail={"cap": cap},
        )
    return str(cap)


def _person(person: object) -> str | None:
    """A person as stored: ``phil`` or ``lisa``, or None for ``general``, nobody's (U1066)."""
    if person not in whose.KINDS:
        raise refuse(
            "swipe-person-invalid",
            f"a phone's person is {', '.join(whose.KINDS)}, and {person!r} is none of "
            f"them, so nothing was changed",
            steps=("name phil or lisa, whose colour its favourites take, or general",),
            origin=_ORIGIN, detail={"person": person},
        )
    return None if person == whose.GENERAL else str(person)


def new_code(store: AnswerStore, now: datetime, cap: str | None = None,
             person: str | None = None) -> tuple[str, str]:
    """A fresh code and when it expires, carrying the cap and the person the phone it
    pairs gets (U1003, U1066). Every older code is removed, so a repeat of digits made
    before never collides with its row. A code made with no cap pairs a phone that reads
    ``mark``, and one with no person a phone whose favourites are general."""
    held = None if cap is None else _cap(cap)
    whose = None if person is None else _person(person)
    code = f"{secrets.randbelow(10 ** CODE_DIGITS):0{CODE_DIGITS}d}"
    expires = stamp(now + timedelta(seconds=CODE_SECONDS))
    with store.immediate() as conn:
        conn.execute("DELETE FROM pair_codes")
        conn.execute(
            "INSERT INTO pair_codes (code_hash, made_at, expires_at, cap, person) "
            "VALUES (?, ?, ?, ?, ?)",
            (_digest(code), stamp(now), expires, held, whose),
        )
    return code, expires


def exchange(store: AnswerStore, code: object, name: object,
             now: datetime) -> tuple[str, str] | None:
    """Spend a live code for a new phone's id and token, or None.

    A refused code, whatever the reason, counts one try against every live code.
    """
    typed = code_of(code)
    wanted = _digest(typed) if typed is not None else ""
    at = stamp(now)
    with store.immediate() as conn:
        live = conn.execute(
            "SELECT code_hash, cap, person FROM pair_codes WHERE used IS NULL AND expires_at > ? "
            "AND tries < ?", (at, CODE_TRIES),
        ).fetchall()
        found = None
        cap = None
        person = None
        for row in live:
            if hmac.compare_digest(row["code_hash"], wanted):
                found, cap, person = row["code_hash"], row["cap"], row["person"]
        if found is None:
            conn.execute(
                "UPDATE pair_codes SET tries = tries + 1 WHERE used IS NULL AND expires_at > ?",
                (at,),
            )
            return None
        conn.execute("UPDATE pair_codes SET used = ? WHERE code_hash = ?", (at, found))
        phone = "phone-" + secrets.token_hex(6)
        token = secrets.token_urlsafe(32)
        conn.execute(
            "INSERT INTO phones (phone, name, token_hash, paired_at, cap, person) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (phone, name_of(name), _digest(token), at, cap, person),
        )
    return phone, token


def phone_for(store: AnswerStore, token: str) -> str | None:
    """The unrevoked phone this token is, or None.

    Every phone's hash is compared, a revoked one included, with no early end.
    """
    wanted = _digest(token)
    found = None
    for row in store.conn.execute("SELECT phone, token_hash, revoked_at FROM phones"):
        matched = hmac.compare_digest(row["token_hash"], wanted)
        if matched and row["revoked_at"] is None:
            found = row["phone"]
    return found


def _later(*stamps: str | None) -> str | None:
    """The latest of ``stamps`` read as instants, as it was stored, or None.

    Compared as times, never as text, so two writers' spellings of an instant
    cannot order it wrongly. A stamp that is not a time is shown as stored
    only when no other is a time, so it is never dropped for nothing."""
    found = [one for one in stamps if one]
    timed = [(moment, one) for one in found if (moment := _instant(one)) is not None]
    if timed:
        return max(timed, key=lambda pair: pair[0])[1]
    return found[0] if found else None


def _instant(text: str) -> datetime | None:
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def listed(store: AnswerStore) -> tuple[Phone, ...]:
    """Every phone ever paired, in the order paired, with when it last synced."""
    rows = store.conn.execute(
        "SELECT phone, name, paired_at, revoked_at, cap, person, landing, "
        "(SELECT recorded_at FROM answers AS a WHERE a.phone = phones.phone "
        " ORDER BY a.arrival DESC LIMIT 1) AS answered, "
        "(SELECT MAX(dealt_at) FROM dealt AS d WHERE d.phone = phones.phone) AS dealt "
        "FROM phones ORDER BY paired_at, phone")
    return tuple(
        Phone(r["phone"], r["name"], r["paired_at"], r["revoked_at"],
              r["cap"] if r["cap"] in rules.CAPS else rules.UNRECORDED_CAP,
              _later(r["answered"], r["dealt"]),
              r["person"] if r["person"] in whose.PEOPLE else whose.GENERAL,
              r["landing"] == LANDING_ON)
        for r in rows
    )


def _known(conn, phone: str, doing: str) -> None:
    if conn.execute("SELECT phone FROM phones WHERE phone = ?", (phone,)).fetchone() is None:
        raise refuse(
            "swipe-phone-unknown",
            f"no phone {phone!r} was ever paired with this library, so none was {doing}",
            steps=("pick a phone `crate swipe phones` lists",),
            origin=_ORIGIN, detail={"phone": phone},
        )


def set_cap(store: AnswerStore, phone: str, cap: str) -> Phone:
    """Change one phone's cap (U1003). It governs every answer applied after, those
    still waiting included. Only the Mac calls this; no route of the service does."""
    held = _cap(cap)
    with store.immediate() as conn:
        _known(conn, phone, "changed")
        conn.execute("UPDATE phones SET cap = ? WHERE phone = ?", (held, phone))
    return next(one for one in listed(store) if one.phone == phone)


def set_person(store: AnswerStore, phone: str, person: str) -> Phone:
    """Assign one phone to a person, or to nobody with ``general`` (U1066). Its favourites
    applied after count as that person's, those still waiting included; one already
    applied stays recorded as whose it was then. Only the Mac calls this; no route of
    the service does."""
    whose = _person(person)
    with store.immediate() as conn:
        _known(conn, phone, "assigned")
        conn.execute("UPDATE phones SET person = ? WHERE phone = ?", (whose, phone))
    return next(one for one in listed(store) if one.phone == phone)


def set_landing(store: AnswerStore, phone: str, on: bool) -> Phone:
    """Turn landing approval on or off for one phone (U1187). Off for every phone until
    this turns it on. Only the Mac calls this; no route of the service does."""
    with store.immediate() as conn:
        _known(conn, phone, "changed")
        conn.execute("UPDATE phones SET landing = ? WHERE phone = ?",
                     (LANDING_ON if on else None, phone))
    return next(one for one in listed(store) if one.phone == phone)


def revoke(store: AnswerStore, phone: str, now: datetime) -> Phone:
    """Revoke one phone for good. Revoking a revoked phone changes nothing.

    Every answer of the phone still waiting is kept, with :data:`REVOKED` as its
    reason, in the revoke's own transaction, so ``swipe apply`` never applies an
    answer of a phone revoked as lost (R-2270). An answer already applied stays.
    """
    with store.immediate() as conn:
        _known(conn, phone, "revoked")
        conn.execute("UPDATE phones SET revoked_at = ? WHERE phone = ? AND revoked_at IS NULL",
                     (stamp(now), phone))
        keep_waiting_of(conn, phone, REVOKED)
    return next(one for one in listed(store) if one.phone == phone)


__all__ = [
    "CODE_DIGITS", "CODE_SECONDS", "CODE_TRIES", "LANDING_ON", "NAME_LIMIT", "REVOKED", "Phone",
    "code_of", "exchange", "listed", "name_of", "new_code", "phone_for", "revoke", "set_cap",
    "set_landing", "set_person", "stamp",
]
