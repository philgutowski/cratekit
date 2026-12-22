"""What ``crate tag measure`` says, each figure beside a plain sentence of what it means (U1203).

One set of sentences, read by the verb's answer and by the report it writes, so
the two never differ. NO TRACK AND NO ARTIST IS NAMED: the report is genres and
counts alone. Layer: modules. Pure.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from cratekit.tagging import genre_sources as sources
from cratekit.tagging import measure

#: The inventory entry the report is written under.
STATE_KEY = "genre_measure_report"

WORTH = "worth-building-on"
NOT_WORTH = "not-worth-building-on"
NOTHING = "nothing-scored"

_SOURCES = {
    sources.BY_HAND: "set by a person",
    sources.BY_CATALOGUE: "given by a catalogue",
    sources.NO_RECORD: "with no record of who gave it",
}

_LEFT = {
    sources.UNREADABLE: "the file could not be read",
    sources.NO_GENRE: "no genre",
    sources.SEVERAL: "more than one genre",
    sources.TOO_COARSE: "a word too broad to be a genre folder",
    sources.GUESSED: "a genre tag guess or tag suggest wrote",
    sources.MISSED: "every catalogue missed the track, so its genre is most likely a guess",
    sources.BY_LABEL: "the genre of its record label, not of the track",
    sources.NO_ARTIST: "no artist, so it cannot be kept apart from its artist's other tracks",
}

_FAILED = {
    "vocal-audio-undecodable": "could not be decoded",
    "vocal-audio-too-large": "too large to decode, a set or a mix",
    "vocal-no-decoder": "needs ffmpeg, which is not on this machine",
    "vocal-inference-failed": "the network failed on it",
    sources.UNREADABLE: "went away while it was heard",
}

_VERDICTS = {
    WORTH: "The model beat both simpler answers, so it may be worth building on.",
    NOT_WORTH: (
        "The model did not beat both simpler answers, so it is not worth building on as it is."
    ),
}
_UNSAID = "so nothing was scored and nothing can be said of the model."


def verdict(figures: Mapping[str, Any]) -> str:
    """The one word answer, off the tracks whose genre is on record alone."""
    if not figures["tracks"]:
        return NOTHING
    return WORTH if figures["beats_both"] else NOT_WORTH


def _judged(summary: Mapping[str, Any]) -> str:
    """The verdict's sentence, and when nothing was scored, why."""
    if summary["verdict"] != NOTHING:
        return _VERDICTS[summary["verdict"]]
    heard = summary["heard"]
    failed = sum(heard["failed"].values())
    if failed and not heard["now"] + heard["kept"]:
        why = f"None of the {failed} tracks could be listened to"
    elif failed:
        why = (
            f"{failed} tracks could not be listened to, and no genre had enough of the rest "
            f"with its genre on record"
        )
    elif summary["sample"] is not None and summary["on_record"]["could_score"]:
        why = "The sample is too small to hold enough tracks of any genre"
    else:
        why = "No genre has enough tracks whose genre is on record"
    return f"{why}, {_UNSAID}"


def _coverage(summary: Mapping[str, Any]) -> str:
    """What part of the library these figures are of."""
    where = "the whole library" if summary["part"] is None else f"the folder {summary['part']}"
    if summary["sample"] is None:
        return f"{summary['chosen']} tracks of {where}, every one that could count."
    return (
        f"A sample of {summary['chosen']} tracks of {where}, out of {summary['chosen_from']} "
        f"that could count, so every count is the sample's."
    )


def _guesses(summary: Mapping[str, Any]) -> str:
    """How far the record of guesses can be trusted."""
    if summary["log_from"] is None:
        said = (
            "This machine has no record of tag writes, so no guess could be told from a "
            "genre of no known source."
        )
    else:
        said = (
            f"This machine's record of tag writes begins on {summary['log_from']}, so a guess "
            f"written before it, or on another machine, reads as a genre of no known source."
        )
    lost = summary["guesses_untied"]
    if lost:
        said += (
            f" {lost} files a guess was written on answer to no track by path or name, so "
            f"they are gone or among the tracks of no known source."
        )
    return said


def _percent(share: float | None) -> str:
    return "none" if share is None else f"{share:.1f}%"


def _listed(counts: Mapping[str, int], words: Mapping[str, str]) -> str:
    said = [f"{count} {words.get(name, name)}" for name, count in counts.items() if count]
    return "; ".join(said) or "none"


def _headline(figures: Mapping[str, Any]) -> str:
    if not figures["tracks"]:
        return "No genre has enough of these tracks to score."
    model, rule, common = figures["model"], figures["rule"], figures["commonest"]
    return (
        f"Of {figures['tracks']} tracks the model named {model['right']} right "
        f"({_percent(model['right_share'])}). Given the same tracks, tag guess's rule named "
        f"{rule['right']} right ({_percent(rule['right_share'])}), answering {rule['answered']} "
        f"of them, and always saying {common['genre']} was right {common['right']} times "
        f"({_percent(common['right_share'])}). A track left unanswered counts as not right."
    )


def lines(summary: Mapping[str, Any]) -> tuple[tuple[str, str, str], ...]:
    """The report's plain sentences, as a key, a title and a sentence each."""
    heard = summary["heard"]
    each = heard["seconds_per_track"]
    failed = sum(heard["failed"].values())
    unread = summary["records_unread"] + summary["log_lines_unread"]
    torn = summary["cache_lines_unread"]
    said = [
        ("verdict", "is it worth building on", _judged(summary)),
        ("measured", "what was measured", _coverage(summary)),
        ("headline", "how often it is right", _headline(summary["on_record"])),
        (
            "with-no-record", "the same, with tracks of no known source",
            _headline(summary["with_no_record"])
            + " Some of these genres may be old guesses, so this figure never decides.",
        ),
        (
            "labels", "what it learned from",
            f"{summary['tracks']} tracks read, their genres: "
            f"{_listed(summary['sources'], _SOURCES)}.",
        ),
        ("left-out", "what was left out", f"{_listed(summary['left_out'], _LEFT)}."),
        ("guesses", "how guesses are known", _guesses(summary)),
        (
            "heard", "how long listening takes",
            f"{heard['now']} tracks heard now and {heard['kept']} kept from before"
            + (f", {each:g} seconds a track" if each is not None else "")
            + (
                f"; {failed} gave nothing: {_listed(heard['failed'], _FAILED)}."
                if failed
                else "."
            )
            + (f" {torn} kept lines could not be read, so were not used." if torn else ""),
        ),
    ]
    if unread:
        said.append(
            (
                "records-unread", "records that could not be read",
                f"{summary['records_unread']} tagging records and {summary['log_lines_unread']} "
                f"lines of the tag write log could not be read, so a guess they name may be "
                f"among the tracks above.",
            )
        )
    return tuple(said)


def _table(head: Iterable[str], rows: Iterable[Iterable[object]]) -> list[str]:
    names = list(head)

    def row(cells: Iterable[object]) -> str:
        return "| " + " | ".join(str(cell).replace("|", "\\|") for cell in cells) + " |"

    return [row(names), row("---" for _ in names), *(row(cells) for cells in rows), ""]


def _figures(figures: Mapping[str, Any]) -> list[str]:
    """One set of tracks' tables, each under the sentence that explains it."""
    out: list[str] = [_headline(figures), ""]
    if figures["tracks"]:
        out += [
            "**By genre.** Right is the share of that genre's tracks the model named "
            "correctly. When it says so is how often the model is right when it gives that "
            "genre as its answer. Rule is tag guess's share right on the same tracks.",
            "",
            *_table(
                ("Genre", "Tracks", "Right", "When it says so", "Rule"),
                (
                    (
                        one["genre"], one["tracks"], _percent(one["right_share"]),
                        _percent(one["named_right_share"]), _percent(one["rule_right_share"]),
                    )
                    for one in figures["genres"]
                ),
            ),
            "**By how sure it is.** The model says how sure it is of each answer, from 0 to 1. "
            "Each row lets it answer only when it is at least that sure: right is the share of "
            "the answers it still gives that are correct, and unanswered the share of tracks "
            "it would leave for something else.",
            "",
            *_table(
                ("At least this sure", "Right", "Unanswered"),
                (
                    (f"{one['cut']:g}", _percent(one["right_share"]),
                     _percent(one["unanswered_share"]))
                    for one in figures["cuts"]
                ),
            ),
            "**By genre, at each level.** Each cell is the share right, then the share left "
            "unanswered.",
            "",
            *_table(
                ("Genre", *(f"{cut:g}" for cut in measure.CUTS)),
                (
                    (
                        one["genre"],
                        *(
                            f"{_percent(at['right_share'])}, {_percent(at['unanswered_share'])}"
                            for at in one["cuts"]
                        ),
                    )
                    for one in figures["genres"]
                ),
            ),
        ]
    if figures["confused"]:
        out += [
            "**What it mixes up most.** Tracks of the first genre the model called the second.",
            "",
            *_table(
                ("Genre", "Named as", "Tracks", "Share of the genre"),
                (
                    (one["genre"], one["named"], one["tracks"], _percent(one["share"]))
                    for one in figures["confused"]
                ),
            ),
        ]
    if figures["unscored"]:
        out += [
            "**Too few tracks to score.** Left out of every figure above, and never counted "
            "as another genre. The model was not taught them, so it could never name one. "
            "Heard is how many of the genre's tracks were listened to.",
            "",
            *_table(
                ("Genre", "Tracks", "Artists", "Heard"),
                (
                    (one["genre"], one["tracks"], one["artists"], one["heard"])
                    for one in figures["unscored"]
                ),
            ),
        ]
    return out


def text(summary: Mapping[str, Any]) -> str:
    """The whole report, in Markdown."""
    out = ["# How well a small model names a genre", ""]
    for _key, title, sentence in lines(summary):
        out += [f"**{title[0].upper()}{title[1:]}.** {sentence}", ""]
    trained = summary["on_record"]["parts"]
    out += [
        "## How it was measured",
        "",
        "A network already trained to tell sounds apart turns each track into 2,048 numbers. "
        "The model learns, for each genre, how much each number counts for or against it, "
        "adds them up for a new track, and names the genre with the largest total.",
        "",
        f"The tracks were dealt into {measure.FOLDS} parts by artist, and each part was named "
        f"by a model taught on the others. Any track sharing an artist, a guest, a remixer or "
        f"a title with a track being named was taken out of the teaching first, so knowing an "
        f"artist's sound never counts as knowing a genre. Artists are read from the artist "
        f"tag, the title and the version, so one named nowhere on a file is not known. "
        f"Tag guess's rule kept the artist's other tracks in the whole library, as it has "
        f"them in real use. It had no playlist here, where a sync pass also gives it the "
        f"playlists a track came in with, so in a pass it may do better. A genre needs {summary['floor']} tracks "
        f"and {measure.MIN_ARTISTS} artists to be scored. The seed was {summary['seed']}.",
        "",
    ]
    if trained:
        out += _table(
            ("Part", "Taught on", "Named", "Taken out"),
            (
                (at + 1, one["trained"], one["scored"], one["taken_out"])
                for at, one in enumerate(trained)
            ),
        )
    out += ["## Tracks whose genre is on record", "", *_figures(summary["on_record"])]
    out += [
        "## With the tracks of no known source too", "",
        "Nothing says who gave these genres. Some may be guesses made before records were "
        "kept, so these figures are for comparison and decide nothing.",
        "", *_figures(summary["with_no_record"]),
    ]
    return "\n".join(out).rstrip() + "\n"


__all__ = ["NOTHING", "NOT_WORTH", "STATE_KEY", "WORTH", "lines", "text", "verdict"]
