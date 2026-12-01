---
title: A job run under nohup from a shell with a terminal is decided attended, so its keychain read may still prompt
found: at the review of #1208, U1013, 2026-12-01.
issue: no
---

**The mechanism.** `secrets.attended` is the gates' controlling terminal test (`core/terminal.py`). A command started under `nohup` from a terminal keeps that terminal, so it reads the keychain with prompts allowed; the brief named such a job as unattended. A worker the job engine spawns runs in a new session and is decided unattended, as is the launchd night.

**Measured cost.** Driven in a pty under `nohup` with standard input null: the read was made with interaction allowed. Whether a sitting's own shells hold a terminal on the Mac was not measured; a person at that terminal can answer the prompt, so the cost is a wait, not a wrong answer. The guide says a command typed at a terminal may still ask, even under `nohup`.

**Closes when:** a run can say it is unattended (a flag or an environment variable the night and the job engine set) and the keychain read honours it. Ledger only.
