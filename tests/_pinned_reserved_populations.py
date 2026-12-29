"""Pinned populations for the at-risk suite, per module or per slug.

Keyed by module, or one slug per line, so cards touching different modules
edit different lines; totals are derived, never hand-edited. The per module
pins are one file per package (U296) in
``tests/ratchets/reserved_causes/<package>.py``, read here into six tables; a
key filed under the wrong package fails at import.

When a pin fails, re-measure on the merged tree, update only the modules that
moved, and put a dated comment on those entries. Do not reintroduce a total tuple.
"""

from __future__ import annotations

import runpy
from pathlib import Path

from tests._refactor_measure import measure

REPO_ROOT = Path(__file__).resolve().parent.parent
PINS_DIRECTORY = REPO_ROOT / "tests" / "ratchets" / "reserved_causes"


# Every declared cause that is not in the reserved table. One slug per line so two cards appending different causes merge cleanly. Re-pin by naming the slug that joined or left, measured on the merged tree.
PINNED_NON_RESERVED_CAUSES = frozenset({
    'account-mirror-ambiguous',  # 2026-10-15, U147: the account mirror joined.
    'adapter-broken',
    'adds-only-violated',  # 2026-12-09, U1092: an adds only commit would change what was there.
    'adopt-entries-failed',
    'adopt-item-absent',
    'adoption-file-unidentifiable',
    'adoption-ledger-unusable',
    'analysis-check-landing-unknown',  # 2026-10-31, U167: analyze check's unknown landing.
    'analysis-suspect',  # 2026-10-31, U167: analyze check's suspect verdict.
    'analysis-write-failed',
    'analyze-adopt-unwritten',  # 2026-11-23, U327: a file analyze adopt could not write.
    'analyzed-leave-unmatched',  # 2026-12-19, U1154: inbox analyzed --leave named a row the playlist does not hold.
    'anlz-modified',
    'app-version-pin-drift',
    'app-version-pin-unrecorded',
    'app-version-probe-refused',  # 2026-11-30, U978: a rekordbox update a probe refused.
    'app-version-unlocated',  # 2026-11-30, U978: rekordbox accept with nothing installed.
    'auth-failed',
    'awaiting-human-action',
    'awaiting-import',
    'favorites-add-invalid',  # 2026-12-01, U989: favorites add given rows or a date it cannot read.
    'favorites-row-unknown',  # 2026-12-01, U989: favorites add given a row no live track is.
    'playlist-add-ambiguous',  # 2026-12-17, U1142: a playlist add's id or path reached several.
    'playlist-add-invalid',  # 2026-12-17, U1142: playlist add given rows or names it cannot read.
    'playlist-add-refused',  # 2026-12-17, U1142: not a playlist a person made, or a name taken.
    'playlist-add-row-unknown',  # 2026-12-17, U1142: a row no live track is.
    'playlist-add-unknown',  # 2026-12-17, U1142: no live playlist at the id or path given.
    'row-baseline-unreadable',  # 2026-12-01, U1026: the record a hand change in rekordbox is told by.
    # 2026-10-12, U138: the session's age rule refusal joined.
    'backup-acknowledgment-backup-too-old',
    'backup-acknowledgment-missing',
    'backup-acknowledgment-no-terminal',
    'backup-facts-unreadable',
    'backup-nothing-ran',
    'backup-transfer-failed',
    'bandcamp-label-unwritten',  # 2026-11-01, U177: a file that would not take its label.
    'bandcamp-record-unusable',  # 2026-10-28, U176: the Bandcamp fetched record joined.
    'blocked-by-pending-action',
    'canary-read-failed',
    'cancelled',
    'catalog-tree-undeclared',
    'catalogue-parse-broken',
    'catalogue-unreachable',
    'cloud-sync-active',
    'cloud-sync-unreadable',
    'collection-row-unmapped',
    'collection-unreadable',
    'config-unusable',
    'converge-tree-unknown',  # 2026-12-29, U1225: converge --tree named a tree the registry lacks.
    'credential-index-unreadable',
    'credential-missing',
    'cutover-already-recorded',
    'cutover-export-missing',
    'cutover-native-write-taken',
    'cutover-open-run',
    'cutover-root-unresolved',
    'cutover-snapshot-missing',
    'cutover-tree-undeclared',
    'cutover-xml-pending',
    'database-backup-running',  # 2026-12-29, U1237: a write refused beside a backup of the database.
    'database-open-failed',
    'db-schema-pin-drift',
    # 2026-11-25, U962: an app answer with no digest, and a digest the run does not offer.
    'decision-digest-mismatch',
    'decision-digest-required',
    'decision-required',
    'decision-stale',
    'decision-unknown-gate',
    'deletion-evidence-incomplete',
    'deletion-reference-set-incomplete',
    'deletion-watermark-unusable',
    'doctor-check-failed',
    'energy-calibration-missing',
    'energy-calibration-unreadable',
    'export-playlist-ambiguous',
    'export-playlist-empty',
    'export-playlist-unknown',
    'export-set-ambiguous',
    # 2026-10-13, U140: the set rename's refusal joined.
    'export-set-rename-unresolved',
    'favorites-class-undeclared',
    'favorites-pink-colour-missing',
    'favorites-source-missing',
    'fork-refused',  # 2026-11-30, U975: the fork and the volume record joined.
    'gate-not-reached',  # 2026-11-06, R-1349: a decide on a gate its run has not reached.
    'governed-tree-absent',
    'inbox-split-batch-unfound',  # 2026-12-22, U1171: inbox split found no INBOX playlist for its batch.
    'inbox-split-name-held',  # 2026-12-22, U1171: a hand made playlist's name no split can adopt.
    'inspiration-folder-undeclared',
    'intake-export-is-stub',
    'intake-flow-absent',
    'intake-jobs-unusable',  # 2026-12-22, U1171: --jobs named a job that is not an account playlist's here.
    'intake-list-unusable',
    'intake-old-undeclared',
    'intake-recognition-failed',
    'intake-recognition-spend-bound',
    'intake-recognition-unready',
    'intake-staging-refused',
    'internal-error',
    'job-driver-held',
    'job-not-retryable',
    'job-schema-mismatch',
    'job-unknown',
    'keep-folder-unresolved',  # 2026-12-03, U1059: a keep folder at the root never or twice.
    'keychain-approval-needed',  # 2026-12-01, U1013
    'label-catalogue-unbound',
    'label-heard-ambiguous',
    'label-heard-invalid',
    'label-heard-no-releases',
    'label-heard-no-year-playlist',
    'label-heard-not-in-playlist',
    'label-heard-not-product-made',
    'label-intent-unusable',
    'label-list-unusable',
    'label-name-invalid',
    # 2026-11-05, U217: the kept label listing a roster cannot read.
    'label-listing-kept-unusable',
    'label-new-playlists-no-folder',
    'label-playlist-unreadable',
    'label-playlists-ambiguous',
    'label-playlists-incomplete',
    # 2026-11-01, R-1091: the kept release reads a full build cannot read.
    'label-playlists-reads-unusable',
    'label-registry-empty',
    'label-sweep-incomplete',
    'label-sync-unanswerable',
    'label-sync-unlisted',  # R-1114, 2026-11-01
    'label-sync-unusable',
    'label-unknown',
    'label-watermark-unusable',
    'library-copied-without-fork',  # 2026-11-30, U975: the fork and the volume record joined.
    'library-database-missing',
    'library-database-not-rekordbox',
    'library-directory-missing',
    'library-export-unusable',
    'library-fingerprint-unreadable',
    'library-fork-unfinished',  # 2026-11-30, U975: the fork and the volume record joined.
    'library-identity-record-unusable',  # 2026-11-30, U975: the fork and the volume record joined.
    'library-paths-majority-unresolved',
    'library-root-unreachable',
    'library-volume-mismatch',
    'library-volume-not-mounted',  # 2026-11-30, U982: a drive away, read off its mount slot.
    'library-volume-unmounted',
    'link-majority-unclear',
    'link-probe-invalid',
    'link-row-unknown',
    'link-value-minority',
    'link-value-unheld',
    'lossy-refused',
    'mapped-volume-mismatch',
    'mapped-volume-unmounted',
    'mixed-permanent-failures',
    'module-extras-missing',
    'mytag-category-template-missing',
    'no-evidence',
    'organize-folder-unknown',  # 2026-12-29, U1246: organize --folder names no mirrored folder.
    'organize-folder-usage',  # 2026-12-29, U1246: --folder beside another step.
    'outbound-account-unbound',
    'outbound-export-required',
    'outbound-item-absent',
    'outbound-ledger-unusable',
    'outbound-record-moved',
    'outbound-remove-refused',
    'path-locked',
    'path-permission-denied',
    'path-read-only',
    'provider-account-mismatch',  # 2026-11-30, U976: another account than the library's.
    'provider-account-rebind-held',  # 2026-11-30, U976: a rebinding over held account state.
    'provider-account-rebind-no-terminal',  # 2026-11-30, U976: a rebinding with nobody there.
    'provider-account-record-unreadable',  # 2026-11-30, U976: a binding that cannot be read.
    'provider-blocked',
    'provider-budget',  # 2026-11-12, U278: the hour's line and its reserve joined.
    'provider-call-ceiling',  # 2026-11-02, U193: the call ceiling's stop joined.
    'provider-cooldown',
    'provider-gate-held',
    'provider-night-budget',  # 2026-11-21, U293: the night pass's line joined.
    'provider-no-answer',  # 2026-12-29, U1223: a call that met only silence joined.
    'pyrekordbox-pin-drift',
    'rating-scale-unknown',
    'rebuild-actor-required',
    'rebuild-derivation-empty',
    'rebuild-derivation-incomplete',
    'rebuild-tree-not-derivable',  # 2026-11-05, U219: the intake tree is not derived.
    'rebuild-tree-not-native',
    'recovery-target-refused',
    'refused-by-policy',
    'rehearsal-verdict-refused',  # 2026-12-01, U964: the app's answer over a rehearsal that differs.
    'rehearsal-copy-incomplete',  # 2026-12-17, U1138: a short copy, refused not planned.
    'rehearsal-library-moved',  # 2026-12-23, U1209: another process wrote it; plan again.
    'rehearsal-required',  # 2026-12-09, U1092: an apply the rule requires a rehearsal for.
    # U134, 2026-10-12: the refill's refusal of a recorded playlist moved out of INBOX.
    'refill-playlist-outside-inbox',
    'removal-sequence-unreadable',
    'rename-incomplete',
    'report-as-of-invalid',
    'resort-plan-stale',  # 2026-11-05, U219: a resort's adds moved after its gate.
    'restore-discards-committed-work',
    'restore-flag-needs-pull',
    'restore-prune-session-open',  # 2026-12-10, U1101; U1109: a snapshot prune over an unread session log.
    'restore-reconciliation-outstanding',
    'restore-record-unusable',
    'restore-staging-occupied',
    'restore-step-failed',
    'restore-tags-unwritten',  # 2026-11-23, R-1924: a file a restore could not put back.
    'restore-target-invalid',
    'restore-target-is-live-root',
    'review-already-resolved',
    'review-file-unusable',
    'review-item-unknown',
    'review-option-unknown',
    'review-queue-undeclared',
    'review-schema-mismatch',
    'review-selection-invalid',
    'root-folder-missing',  # 2026-11-01, U169: a --root that names no folder.
    'routing-destination-renamed',
    'routing-ledger-unusable',
    'routing-outstanding',
    # 2026-10-31, U168: run decide --continue over a run that keeps no command line.
    'run-not-continuable',
    'schedule-agent-unusable',  # 2026-11-21, U295: the installed agent is not the night's.
    'schedule-agent-unwritten',  # 2026-11-21, U295: the schedule's plist could not be written.
    'schedule-crate-unresolved',  # 2026-11-21, U295: no crate to schedule.
    'schedule-launchctl-failed',  # 2026-11-21, U295: launchctl answered a failure.
    'schedule-platform-unsupported',  # 2026-11-21, U295: no launchd here.
    'session-committed-unverified',
    'session-lock-held',
    'set-playlist-unnamed',
    'setbuild-anchor-ambiguous',
    'setbuild-anchor-not-indexed',
    'setbuild-anchor-outside-library',
    'setbuild-anchor-unknown',
    'setbuild-from-sets-flag-unused',  # 2026-12-09, U1087: setbuild --from-sets.
    'setbuild-saved-pages-unused',  # 2026-12-18, U1147: --saved-pages without --from-sets.
    'setbuild-no-sets',  # 2026-12-09, U1087: setbuild --from-sets.
    'setbuild-pairings-folder-ambiguous',  # 2026-12-09, U1087: setbuild --from-sets.
    'setbuild-pairings-unusable',  # 2026-12-09, U1087: setbuild --from-sets.
    'setbuild-playlist-refused',  # 2026-12-18, U1143: a folder, smart or removed playlist named.
    'setbuild-playlists-flag-unused',  # 2026-12-18, U1143: a flag --from-playlist does not read.
    'setbuild-playlists-minutes-missing',  # 2026-12-18, U1143: --from-playlist with no minutes.
    'setbuild-sources-unread',  # 2026-12-09, U1087: setbuild --from-sets.
    'setbuild-rows-file-exists',  # 2026-12-18, U1143: a row id file already there.
    'setbuild-supplied-needs-unowned',
    'setbuild-unowned-key-missing',
    'smoke-test-failed',
    'snapshot-check-temp-full',  # 2026-11-13, R-1677: the check's throwaway copy with no room.
    'snapshot-integrity-failed',
    'snapshot-store-full',
    'soft-delete-marker-unreadable',
    'staging-held',  # 2026-11-21, U293: one pass stages at a time.
    'status-owed-unreadable',  # 2026-12-22, U1188: crate status --owed could not read a source.
    'swipe-batch-invalid',  # 2026-12-01, U985: a phone's batch refused whole.
    'swipe-cap-invalid',  # 2026-12-01, U1003: a phone's cap named neither remove nor mark.
    'swipe-person-invalid',  # 2026-12-07, U1066: a phone's person named none of the three.
    # 2026-12-01, U1008: the login item that keeps crate swipe serve running.
    'swipe-login-item-crate-unresolved',
    'swipe-login-item-launchctl-failed',
    'swipe-login-item-port-unfixed',
    'swipe-login-item-unsupported',
    'swipe-login-item-unwritten',
    'swipe-phone-unknown',  # 2026-12-01, U993: a revoke named no paired phone.
    'swipe-plan-incomplete',  # 2026-12-01, U990: the membership walk not shown whole.
    'swipe-playlist-doubled',  # 2026-12-01, U1003: two Liked or Disliked recorded.
    'swipe-playlist-missing',  # 2026-12-01, U1003: a recorded Liked or Disliked gone.
    'swipe-playlist-unknown',  # 2026-12-01, U986: a deal named no live playlist.
    'swipe-serve-unavailable',  # 2026-12-01, U993: the loopback port was taken.
    'swipe-store-unusable',  # 2026-12-01, U985: the swipe answers store.
    'sync-artifacts-unusable',
    'sync-leftovers-unusable',  # 2026-12-09, U1088: the leftovers log of marked playlists.
    'sync-mark-record-unusable',
    'sync-marks-blocked',
    'sync-only-refused',  # 2026-12-22, U1167: --only names what the pass cannot take.
    'sync-pair-account-lagging',  # 2026-11-06, U226: a pair held while its account window lags.
    'sync-pair-account-settling',  # 2026-11-06, U231: a pair held while its sent account order is unread.
    # 2026-10-10, U130: the four sync pair causes joined.
    'sync-pair-conflict',
    'sync-pair-out-of-scope',
    'sync-pair-steps-unwritten',  # 2026-11-05, U210: a write step it could not record.
    'sync-pair-store-unusable',
    'sync-pair-unknown',
    # 2026-11-05, U221: sync release names no twin, or a name that is no twin's.
    'sync-release-not-a-twin',
    'sync-release-unnamed',
    'sync-source-lookups-failed',
    'sync-removed-withdrawn-record-unusable',  # 2026-12-11, R-2653: the record of what sync removed kept.
    'sync-unavailable-record-unusable',  # 2026-11-21, U320: the record of not found answers.
    'sync-watermark-unusable',
    'tag-folder-unwritten',  # 2026-10-31, U178: a file that would not take its genre.
    # 2026-12-29, U1244: tag energy's refusals, a band set by hand on chosen files.
    'tag-energy-no-bands',
    'tag-energy-no-rows',
    'tag-energy-playlist-unknown',
    'tag-energy-unwritten',
    # 2026-12-16, U1125: tag peak's refusals, the Peak mark set or cleared on chosen files.
    'tag-peak-no-band',
    'tag-peak-no-rows',
    'tag-peak-playlist-unknown',
    'tag-peak-unwritten',
    'tag-remap-unwritten',
    'tag-retag-folder-unknown',
    # 2026-11-23, U340: tag second's refusals, a second genre set or cleared on chosen files.
    'tag-second-genre-undeclared',
    'tag-second-no-rows',
    'tag-second-playlist-unknown',
    'tag-second-rows-unreadable',
    'tag-second-unwritten',
    'tag-second-usage',
    'tag-retag-unwritten',  # 2026-11-01, R-1103: a file that would not take its corrected genre.
    'tag-set-scope-unknown',  # 2026-11-23, U339: the rows tag set was asked about.
    'tag-set-unwritten',  # 2026-11-23, U339: a file that would not take its set genre.
    'tag-suggest-unwritten',
    'target-lufs-out-of-range',
    # 2026-11-02, U194: the answers to an off taxonomy word joined.
    'taxonomy-genre-unknown',
    'taxonomy-word-refused',
    'taxonomy-word-unwritten',
    'trash-unavailable',
    'tree-convergence-unusable',
    'tree-registry-unusable',
    'tree-unconverged',
    'unavailable-permanent',
    'unavailable-transient',
    'unland-row-refused',  # 2026-12-19, U1156: intake unland's refusals.
    'unland-rows-invalid',  # 2026-12-19, U1156: intake unland's refusals.
    'vocal-calibration-unreadable',
    'vocal-cut-out-of-range',
    'whitelist-violation',
    'write-lock-held',
    'yt-dlp-missing',
})

# Reserved table size. Moves only when a reservation is added or removed.
# 2026-11-05, U211: rekordbox-absence-unconfirmed joined the backup reservations.
# 2026-11-21, #893: library-root-foreign and library-root-unproven joined them.
# 2026-11-30, U977: backup-destination-foreign and backup-destination-unreadable joined them.
# 2026-12-14, U1122: destination-too-small joined the mastering reservations.
# 2026-12-14, U1123: split-invalid joined them.
# 2026-12-29, U1237: backup-database-changed joined the backup reservations.
PINNED_RESERVED_CAUSE_COUNT = 36

#: What a package's file may define, and the table each one feeds:
#: ``KEBAB_LITERALS`` (kebab-shaped literals per module), ``NAMED_WITHOUT_OWN``
#: and ``NAMED_WITH_OWN`` (modules holding a name resolving to a cause, without
#: and with each file's own enum declarations), ``NAMED_WITH_INTEGER`` (those
#: also holding an in-range integer), ``LITERAL_HOLDERS`` and
#: ``LITERAL_HOLDERS_WITH_INTEGER`` (the same under the old literal-only rule).
PER_MODULE_TABLES = (
    "KEBAB_LITERALS",
    "NAMED_WITHOUT_OWN",
    "NAMED_WITH_OWN",
    "NAMED_WITH_INTEGER",
    "LITERAL_HOLDERS",
    "LITERAL_HOLDERS_WITH_INTEGER",
)


def read_package_pins(directory: Path) -> dict[str, dict[str, object]]:
    """Merge every package's file into one mapping per table.

    A file may define only the six tables, keyed only by its own package's
    modules; anything else is refused at import.
    """
    merged: dict[str, dict[str, object]] = {name: {} for name in PER_MODULE_TABLES}
    for path in sorted(directory.glob("*.py")):
        package = path.stem
        defined = {
            name: value for name, value in runpy.run_path(str(path)).items() if name.isupper()
        }
        unknown = sorted(set(defined) - set(PER_MODULE_TABLES))
        if unknown:
            raise ValueError(f"{path.name} defines {unknown}, which is none of {PER_MODULE_TABLES}")
        for name, table in defined.items():
            for key in table:
                owner = measure.package_of_path(f"{measure.SOURCE}/{key}")
                if owner != package:
                    raise ValueError(
                        f"{path.name} pins {key!r} in {name}, a module of {owner!r}: "
                        f"it belongs in {owner}.py"
                    )
                merged[name][key] = table[key] if isinstance(table, dict) else None
    return merged


_PINS = read_package_pins(PINS_DIRECTORY)

PINNED_KEBAB_LITERALS_BY_MODULE = _PINS["KEBAB_LITERALS"]
PINNED_NAMED_WITHOUT_OWN = _PINS["NAMED_WITHOUT_OWN"]
PINNED_NAMED_WITH_OWN = _PINS["NAMED_WITH_OWN"]
PINNED_NAMED_WITH_INTEGER = frozenset(_PINS["NAMED_WITH_INTEGER"])
PINNED_LITERAL_HOLDERS = _PINS["LITERAL_HOLDERS"]
PINNED_LITERAL_HOLDERS_WITH_INTEGER = frozenset(_PINS["LITERAL_HOLDERS_WITH_INTEGER"])
