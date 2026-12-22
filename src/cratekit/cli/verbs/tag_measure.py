"""``crate tag measure``: how well a small model trained on the library's own tracks
names a genre (U1203). IT MEASURES AND WRITES NO GENRE.

It reads every audio file's tags, keeps the ones whose genre a person or a
catalogue gave (:mod:`cratekit.tagging.genre_sources`), turns each into numbers
saying how it sounds (:mod:`cratekit.analysis.sound`), and scores a linear model on
tracks whose artist it never heard (:mod:`cratekit.tagging.measure`).

IT OPENS NO DATABASE, ASKS NO SERVICE AND WRITES TWO FILES, both in the library's
state directory: the kept vectors, so a stopped run resumes, and the report. The
extra is asked for only when a vector is missing, so a finished run is reported
again on a machine without it.

NOT A JOB: a vector is kept as it is made, so running the verb again is the resume.

Layer: cli. It reads the tag write log, as ``adopt backfill`` does, and hands what
it says to the engine, which reaches no cli module.
"""

from __future__ import annotations

import argparse
import time
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from cratekit.cli import tag_writes
from cratekit.cli.findings import Finding, Status
from cratekit.cli.output import Envelope, load_config
from cratekit.core import active_taxonomy, config, discovery, tag_write_log
from cratekit.core.cause import Outcome, refuse
from cratekit.tagging import artifacts, feature_cache, genre_sources, measure, measure_report
from cratekit.tagging import tag as tag_engine
from cratekit.tagging.genre_sources import NO_RECORD, Track, genre_key

_ORIGIN = ("cli", "tag_measure")

#: How often a long run says where it is.
SAID_EVERY = 25


def _at_least(least: int) -> Callable[[str], int]:
    """An argument that must be a whole number of at least ``least``."""

    def read(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            value = least - 1
        if value < least:
            raise argparse.ArgumentTypeError(
                f"must be a whole number of {least} or more, found {text!r}"
            )
        return value

    return read


def build(parser, entry) -> None:
    """Declare the surface. ``entry`` is untyped so this layer does not name it."""
    del entry
    parser.add_argument(
        "folder", nargs="?", default=None,
        help="the folder of tracks to learn from and score, every folder under it "
        "included; the whole library when not given",
    )
    parser.add_argument(
        "--sample", type=_at_least(1), default=None, metavar="N",
        help="listen to N tracks only, spread evenly over the ones that count, the "
        "ones whose genre is on record first; what they cost says what the rest will",
    )
    parser.add_argument(
        "--floor", type=_at_least(2), default=measure.FLOOR, metavar="N",
        help=f"the fewest tracks a genre needs to be scored (default {measure.FLOOR})",
    )
    parser.add_argument(
        "--seed", type=_at_least(0), default=0, metavar="N",
        help="which of the many fair ways to deal the tracks into parts is used; the "
        "same seed gives the same figures (default 0)",
    )
    parser.set_defaults(_handler=tag_measure)


def _folder(ctx, cfg: config.Config) -> Path:
    """The folder to measure, with the library mounted, since the state is written on
    it. One inside the library is spelled as the library spells it, however it was
    reached, so a file is one file to the records, the cache and the rule."""
    root = Path(cfg.library.root)
    if not root.is_dir():
        raise refuse(
            "library-volume-unmounted",
            f"the library root {root} is not a directory on this machine, so there is "
            f"nowhere to keep what was measured; nothing was read",
            steps=("mount the library volume and run tag measure again",),
            origin=_ORIGIN,
            detail={"library": str(root)},
        )
    if ctx.args.folder is None:
        return root
    folder = Path(ctx.args.folder).expanduser().absolute()
    if not folder.is_dir():
        raise refuse(
            "source-missing",
            f"{folder} is not a folder, so there are no tracks to measure",
            steps=("name a folder of tracks, or none for the whole library",),
            origin=_ORIGIN,
            detail={"folder": str(folder)},
        )
    return _spelled(folder, root)


def _spelled(path: Path, root: Path) -> Path:
    """A path as the library spells it when it leads into the library, else as given."""
    try:
        return root / path.resolve().relative_to(root.resolve())
    except ValueError:
        return path


def _walk(folder: Path, root: Path) -> tuple[list[Path], list[Path], list[dict[str, str]]]:
    """The files to measure, those and every file of the library, and what the walks
    could not see.

    THE FOLDER IS WALKED ITSELF, never picked out of the library's walk, which passes
    over a linked or a hidden folder a person may name. THE LIBRARY IS READ WHOLE
    WHATEVER THE FOLDER, since ``tag guess`` asks all of it about an artist.
    """
    scan = discovery.scan_audio(folder, recursive=True)
    warnings = list(discovery.walk_warnings(scan.skipped_links, scan.unreadable, verb="measured"))
    asked = list(dict.fromkeys(_spelled(folder / item, root) for item in scan.items))
    if folder == root:
        return asked, asked, warnings
    whole = discovery.scan_audio(root, recursive=True)
    warnings += discovery.walk_warnings(whole.skipped_links, whole.unreadable, verb="read")
    return asked, list(dict.fromkeys([*asked, *(root / item for item in whole.items)])), warnings


def spread(tracks: Sequence[Track], count: int) -> list[Track]:
    """At most ``count`` tracks at an even stride, so the same tree gives the same ones."""
    if len(tracks) <= count:
        return list(tracks)
    return [tracks[at * len(tracks) // count] for at in range(count)]


def _chosen(
    usable: Sequence[tuple[Track, str]], floor: int, sample: int | None
) -> list[tuple[Track, str]]:
    """The tracks to listen to: genres large enough to score, those on record first,
    so a run that is stopped or sampled has the headline's tracks before the others'."""
    enough, _small = measure.sized([track for track, _ in usable], floor)
    known = [one for one in usable if one[1] != NO_RECORD and genre_key(one[0].genre) in enough]
    unknown = [one for one in usable if one[1] == NO_RECORD and genre_key(one[0].genre) in enough]
    if sample is None:
        return known + unknown
    first = spread(known, sample)
    return first + spread(unknown, sample - len(first))


def _require_extra() -> None:
    from cratekit.analysis import vocals

    vocals.require_extra("measuring how a track sounds", origin=_ORIGIN)


def _hear(track: Track, cache: feature_cache.Cache) -> tuple[feature_cache.Kept | None, str]:
    """One track's vector made now and kept, or None and why there is none."""
    from cratekit.analysis import sound, vocals

    began = time.perf_counter()
    vector, why = sound.hear(track.path)
    if why == vocals.REASON_MODEL_UNAVAILABLE:
        # EVERY TRACK AFTER IT WOULD SAY THE SAME, and none is at fault.
        raise vocals.unusable("measuring how a track sounds", origin=_ORIGIN)
    if vector is None:
        return None, why
    kept = cache.put(track.path, vector, time.perf_counter() - began)
    return kept, "" if kept is not None else genre_sources.UNREADABLE


def _listen(
    chosen: Sequence[tuple[Track, str]], cache: feature_cache.Cache, progress: Any
) -> tuple[list[measure.Example], list[float], Counter[str], int]:
    """Every chosen track's vector, kept or made now: the examples, the seconds each
    took whenever it was made, why any has none, and how many were made now."""
    held = [cache.get(track.path) for track, _ in chosen]
    missing = held.count(None)
    if missing:
        _require_extra()
        from cratekit.analysis import vocals

        vocals.bind_default()
    examples: list[measure.Example] = []
    seconds: list[float] = []
    failed: Counter[str] = Counter()
    done = 0
    for (track, source), kept in zip(chosen, held, strict=True):
        if kept is None:
            kept, why = _hear(track, cache)
            failed[why] += kept is None
            done += 1
            if progress is not None and done % SAID_EVERY == 0:
                progress(f"heard {done} of {missing} track(s) not heard before")
        if kept is not None:
            examples.append(measure.Example(track, source, kept.vector))
            seconds.append(kept.seconds)
    failed = +failed
    return examples, seconds, failed, missing - failed.total()


def _recipe() -> str:
    from cratekit.analysis import sound

    return sound.RECIPE


def _require_numbers() -> None:
    """numpy, which the extra brings: without it not even kept vectors can be scored."""
    try:
        import numpy  # noqa: F401
    except ImportError:
        _require_extra()
        raise


def _unscored(
    found: dict[str, Any], every: Sequence[Track], held: Sequence[measure.Example]
) -> list[dict[str, Any]]:
    """Every genre these figures say nothing of, by its count in the folder and how
    many of its tracks were heard, so one that was never heard is named still."""
    scored = {genre_key(one["genre"]) for one in found["genres"]}
    heard = Counter(genre_key(one.track.genre) for one in held)
    _enough, sizes = measure.sized(every, len(every) + 1)
    spelled = measure.spellings(every)
    return [
        {
            "genre": spelled[one.genre], "tracks": one.tracks, "artists": one.artists,
            "heard": heard[one.genre],
        }
        for one in sizes
        if one.genre not in scored
    ]


def tag_measure(ctx) -> Envelope:
    """Read, listen, score and report. Writes the kept vectors and the report alone."""
    cfg = load_config(_ORIGIN)
    root = Path(cfg.library.root)
    folder = _folder(ctx, cfg)
    _require_numbers()
    declared = active_taxonomy.load(cfg)
    asked, every, warnings = _walk(folder, root)
    progress = getattr(ctx, "progress", None)
    if progress is not None:
        progress(f"reading the tags of {len(every)} track(s)")
    read = {path: genre_sources.read_track(path) for path in every}
    tracks = [read[path] for path in asked]
    reports, reports_unread = artifacts.every_committed(cfg)
    log = tag_write_log.read()
    records = genre_sources.index(
        reports, tag_writes.last_written(log, "genre", genre_sources.GUESSING)
    )
    sources = [
        (track, genre_sources.source_of(track, records, declared)) for track in tracks
    ]
    counts = Counter(source for _, source in sources)
    usable = [one for one in sources if one[1] in genre_sources.USABLE]
    chosen = _chosen(usable, ctx.args.floor, ctx.args.sample)
    cache = feature_cache.Cache(cfg, _recipe())
    examples, seconds, failed, made = _listen(chosen, cache, progress)

    rule = measure.Rule.over([one for one in read.values() if one.readable], declared)
    if progress is not None:
        progress(f"scoring {len(examples)} track(s)")

    def scored(sources_in: tuple[str, ...]) -> dict[str, Any]:
        held = [one for one in examples if one.source in sources_in]
        found = measure.figures(
            measure.measure(held, rule, floor=ctx.args.floor, seed=ctx.args.seed)
        )
        members = [track for track, source in usable if source in sources_in]
        enough, _small = measure.sized(members, ctx.args.floor)
        return found | {"unscored": _unscored(found, members, held), "could_score": len(enough)}

    everything = _chosen(usable, ctx.args.floor, None)
    summary: dict[str, Any] = {
        "folder": str(folder),
        "part": None if folder == root else tag_engine.relative(folder, root),
        "tracks": len(tracks),
        "sources": {name: counts[name] for name in genre_sources.USABLE},
        "left_out": {name: counts[name] for name in genre_sources.LEFT_OUT},
        "sample": ctx.args.sample if len(chosen) < len(everything) else None,
        "floor": ctx.args.floor,
        "seed": ctx.args.seed,
        "chosen": len(chosen),
        "chosen_from": len(everything),
        "heard": {
            "kept": len(examples) - made,
            "now": made,
            "failed": dict(sorted(failed.items())),
            "seconds_per_track": round(sum(seconds) / len(seconds), 2) if seconds else None,
        },
        "guesses_untied": genre_sources.untied(records, read.values()),
        "log_from": min(log.rows, key=lambda row: row.at).at.date().isoformat()
        if log.rows
        else None,
        "records_unread": reports_unread,
        "log_lines_unread": log.unreadable,
        "cache_lines_unread": cache.unreadable,
        "on_record": scored(genre_sources.ON_RECORD),
        "with_no_record": scored(genre_sources.USABLE),
    }
    summary["verdict"] = measure_report.verdict(summary["on_record"])
    report = config.state_path(measure_report.STATE_KEY, cfg)
    config.atomic_write_bytes(measure_report.text(summary).encode("utf-8"), report)
    summary["report"] = str(report)
    return ctx.envelope(
        data={
            "checks": [
                Finding(
                    key=f"measure.{key}", title=title, status=Status.INFO, detail=detail
                ).to_json()
                for key, title, detail in measure_report.lines(summary)
            ],
            "summary": summary,
        },
        outcome=Outcome.OK if summary["with_no_record"]["tracks"] else Outcome.NO_OP,
        warnings=warnings,
    )


__all__ = ["build", "spread", "tag_measure"]
