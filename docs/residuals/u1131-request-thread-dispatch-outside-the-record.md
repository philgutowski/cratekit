---
title: A verb a request thread dispatches inside swipe serve is read outside any record of the serving dispatch
found: at the review of #1555, U1131, 2026-12-17.
issue: no
---

**The mechanism.** U1131 keeps, in a context variable, what a continued verb's dispatch already reported, so `run decide --continue` says each boundary line once. A new thread starts with that variable empty, so a dispatch made on another thread, such as `swipe serve`'s request threads calling the dispatcher, is never a continuation of the serving dispatch, and the serving verb's own boundary still counts the process totals those requests moved. This is origin/main's behaviour unchanged, and only a continuation subtracts.

**Measured cost.** Not driven. The verbs the swipe server dispatches make no provider calls that the review knew of, so no spend line is known to be doubled.

**Closes when:** a request thread's dispatch is shown to reach the provider or the keychain, and the serving verb's line is then read against it. Ledger only.
