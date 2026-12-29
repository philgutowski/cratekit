"""A plain name for every declared gate, as the menu bar app says it (U1041).

The app names a waiting gate by what it does, never by its id: "Landing
approval", not ``intake.land.native``. The names live in this one table
beside the registry, and ``tests/test_gate_names.py`` fails the build when a
gate is declared with no name here, or a name is kept for a gate no verb
declares, so a new gate cannot reach the menu as an id.

Layer note: CLI. It imports the registry only to be checked against it.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Mapping

#: Each declared gate's plain name, a short noun phrase in sentence case.
PLAIN_NAMES: Mapping[str, str] = MappingProxyType(
    {
        "account.rebind.confirm": "Account release",
        "adopt.apply.approve": "Adoption approval",
        "adopt.backfill.approve": "Genre move backfill",
        "adopt.move.approve": "Track move approval",
        "analyze.adopt.confirm": "Key and tempo adoption",
        "delete.review.confirm": "Delete review",
        "export.archive.confirm": "Set archive approval",
        "export.playlist.confirm": "Playlist export",
        "export.prune.confirm": "Remote playlist trim",
        "export.set.confirm": "Set export",
        "export.set.rename": "Set playlist rename",
        "favorites.add.approve": "New favourites",
        "favorites.backfill.approve": "Favourites backfill",
        "favorites.order.approve": "Favourites order",
        "favorites.refresh.approve": "Favourites refresh",
        "favorites.split.approve": "Favourites split",
        "inbox.analyzed.approve": "Analysed tracks cleanup",
        "inbox.refill.approve": "Inbox refill",
        "inbox.rotate.approve": "Inbox rotation",
        "inbox.split.approve": "Inbox split",
        "intake.file.native": "Single file import",
        "intake.inspiration.approve": "Inspiration playlist",
        "intake.land.confirm": "Landing file approval",
        "intake.land.native": "Landing approval",
        "intake.set.account.confirm": "Set save to the account",
        "intake.shelve.native": "Shelving approval",
        "intake.unland.confirm": "False match removal",
        "label.heard.confirm": "Heard releases",
        "label.mark.confirm": "Label playlists taken",
        "label.playlists.confirm": "Label playlists build",
        "label.playlists.crawl": "Label catalogue read",
        "label.prune.confirm": "Label playlist trim",
        "label.sync.confirm": "Label download",
        "metadata.mytags-vocals.confirm": "Vocal tags",
        "name.apply.confirm": "Rename approval",
        "organize.account.apply": "Account tidy",
        "organize.rekordbox.approve": "Library tidy",
        "playlist.add.approve": "Tracks onto a playlist",
        "playlist.redate.account": "Account playlist dates",
        "playlist.redate.approve": "Playlist dates",
        "profile.set.apply": "Module change",
        "rebuild.accept": "Tree acceptance",
        "rekordbox.accept.apply": "rekordbox version acceptance",
        "repair.link.confirm": "Link repair",
        "repair.numbers.confirm": "Playlist numbering repair",
        "repair.paths.confirm": "Path repair",
        "repair.rows.confirm": "Row repair",
        "restore.prune.confirm": "Snapshot prune",
        "backup.prune.confirm": "Remote snapshot prune",
        "restore.run.confirm": "Restore",
        "route.inbox.apply": "Routing approval",
        "route.resort.apply": "Routing tree additions",
        "run.retire.confirm": "Old gate retirement",
        "session.ack.backup": "Backup check",
        "session.release.confirm": "Lock release",
        "setbuild.from_sets.confirm": "Pairing playlists",
        "swipe.apply.confirm": "Swipe apply",
        "swipe.unheart.confirm": "Account unheart",
        "swipe.unlist.confirm": "Account playlist removal",
        "sync.all.favorites.confirm": "Full sync hearts",
        "sync.favorites.confirm": "Account hearts",
        "sync.mark.confirm": "Playlists taken",
        "sync.pair.account": "Account playlist pairing",
        "sync.pair.rekordbox": "Library playlist pairing",
        "sync.release.approve": "Twin release",
        "sync.removed.confirm": "Removed tracks",
        "sync.removed.retire": "Playlist retirement",
        "sync.strip.confirm": "Downloaded prefix removal",
        "sync.taken.confirm": "Taken playlists record",
        "sync.twins.approve": "Twin playlists",
        "sync.unmark.confirm": "Playlist title restore",
        "tag.campaign.approve": "Genre campaign",
        "tag.energy.confirm": "Energy band",
        "tag.peak.confirm": "Peak band",
        "tag.remap.confirm": "Genre remap",
        "tag.retag.confirm": "Genre correction",
        "tag.rows.confirm": "Genre to rows",
        "tag.second.confirm": "Second genre",
        "tag.set.confirm": "Genre change",
        "tag.suggest.confirm": "Suggested genres",
        "taxonomy.alias.apply": "Genre alias",
        "taxonomy.folder.apply": "Genre folder",
        "taxonomy.upgrade.apply": "Taxonomy upgrade",
        "tree.cutover.approve": "Tree cutover",
        "tree.revert.approve": "Tree revert",
        "write.cloudsync.unreadable": "Cloud sync check",
    }
)


def plain_name(gate: str) -> str | None:
    """The plain name of ``gate``, or None for a gate this build does not declare."""
    return PLAIN_NAMES.get(gate)


__all__ = ["PLAIN_NAMES", "plain_name"]
