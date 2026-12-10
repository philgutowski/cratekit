---
title: SQLAlchemy is not pinned, so the Mac and the cloud container run different minor versions and the Linux battery does not measure the Mac's library
found: at the build of #1465, U1104, 2026-12-10.
issue: no
---

**The mechanism.** `pyproject.toml` pins `pyrekordbox==0.4.4` and leaves
SQLAlchemy to it, so a venv takes whatever SQLAlchemy 2 resolves when it is
built: 2.0.51 on the Mac, 2.1.10 in the container. 2.1 flushes the session on
a textual read and 2.0 does not, which is what U1104 found behind four tests
that read differently on each.

**Measured cost.** Maintainer facing: a refusal's order read green on Linux
and red on the Mac and stopped a release cut. A DJ installing fresh gets 2.1.

**Closes when:** a decision on pinning SQLAlchemy to one minor version, or a
CI job on the other, so both are measured. Ledger only.
