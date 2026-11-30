---
title: The suite's Mac shaped volume identity reaches a test's own process and not a child it launches
found: at the review of #1116, U980, 2026-11-30.
issue: no
---

**The mechanism.** `tests/conftest.py` `_a_platform_with_no_adapter_answers_like_a_mac` replaces `preflight.default_identity_provider` with a monkeypatch, which lives in the test's own process. A test that saves a config recording the synthetic volume and drives `crate status` or `crate doctor` in a child process reads the null adapter there, so the child resolves `identity_unavailable` on Linux and reads the record at the root, where the Mac's real adapter resolves `foreign_volume` and withholds it. Such a test is green in the cloud and red on the Mac, the shape U980 was filed for.

**Measured cost.** None today. The review drove 19 test files that launch a child with a hook logging every mount state the child resolves; none of their children resolved one. A child launched with a rebuilt environment would escape the hook, which was not measured.

**Closes when:** the guard reaches a child, for instance through an environment variable the product's own adapter selection honours or a `sitecustomize` on the children's path, or a test that launches a child is held to injecting its own identity. Ledger only: maintainer facing.
