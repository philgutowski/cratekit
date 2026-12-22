# Residual findings

Findings that are accepted but not yet fixed. The Definition of Done requires
this file to be current before each merge, so a known problem is a recorded
decision rather than something a future reader has to rediscover.

Each entry says what was found, why it was not fixed here, and what closes it.

The older findings are archived by number range in `docs/ledger/`, every entry
byte for byte as filed, and `board.py residuals --search WORDS` searches them
all. An amendment to an archived entry is made in its archive file.

---

## R-2898. Whether the hook's extracted rclone survives into a later session's checkout is unmeasured

**Found:** at the review of #1691, U1176, 2026-12-22.

**The mechanism.** `scripts/cloud_session.sh` reuses `.cloud-rclone/usr/bin/rclone` when the checkout already holds it, and fetches once more when that copy cannot say its version. Every cloud session today starts from a fresh clone, so the reuse path runs only within a container whose hook runs twice, such as a resumed session; whether a resumed container keeps the ignored folder, and whether a hook killed partway through `dpkg -x` leaves one, was driven only with stand ins.

**Measured cost.** Not driven on a real resume. At worst a session start fetches about 20 MB again; a copy that cannot run is fetched once more and never put on PATH.

**Closes when:** a resumed cloud session's hook note is read and says the reused version. Ledger only.
