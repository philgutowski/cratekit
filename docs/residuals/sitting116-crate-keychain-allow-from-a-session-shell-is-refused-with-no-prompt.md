---
title: crate keychain allow run from a coding session's shell is refused with no prompt, so only Terminal can approve an interpreter
found: at sitting 116, A251 (#1249), 2026-12-02.
issue: no
---

**The mechanism.** After the provider session was saved by one interpreter, `crate keychain allow` and the attended skill's keychain touch, run from the session's own shell for the night's and the installed interpreters, each returned Security status -25293 and raised no SecurityAgent window. The same `crate keychain allow`, pasted by Phillip into Terminal, raised the prompt, and Always Allow made all three interpreters read five of five.

**Measured cost.** Two hand steps for Phillip at Terminal in one sitting, and an orchestrator that cannot repair a locked out interpreter itself. Why the session's shell cannot raise the prompt (no window server session for its process, or the security session it inherits) was not measured.

**Closes when:** U1054 (#1330) keeps every interpreter's access through a save, so no prompt is needed, or `crate keychain allow` says plainly when it is run where no prompt can be shown. Ledger only.
