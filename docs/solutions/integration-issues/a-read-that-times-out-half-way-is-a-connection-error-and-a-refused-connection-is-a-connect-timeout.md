---
title: "A read that times out half way arrives as a connection error, and a refused connection is a connect timeout by class"
date: 2026-12-29
category: integration-issues
module: "src/cratekit/core/provider_gate.py"
problem_type: integration_issue
component: tooling
severity: medium
root_cause: wrong_api
resolution_type: code_fix
applies_when:
  - "Code asks whether a requests failure was the other side going silent"
  - "A limit is set on a call whose body requests reads before it returns"
symptoms:
  - "An answer that stops half way is not caught by except requests.Timeout"
  - "A computer that is offline is told the provider did not answer in time"
tags:
  - requests
  - urllib3
  - timeout
  - provider-gate
---

# A read that times out half way arrives as a connection error, and a refused connection is a connect timeout by class

## Problem

U1223 gave every provider call a limit on silence and had to tell silence from
any other failure. `isinstance(exc, requests.Timeout)` is wrong one way, and
looking inside the error for urllib3's timeout classes is wrong the other way.

## Cause

Measured with requests over urllib3 2, against a listener on this machine:

- Silence before the headers is `requests.ReadTimeout`. Silence after some of
  the body is `requests.ConnectionError`, whose only argument is urllib3's
  `ReadTimeoutError`: requests reads the body after the send returned and
  converts it there.
- urllib3's `NewConnectionError`, a connection refused at once, is a subclass of
  its `ConnectTimeoutError`.

## Solution

`provider_gate._silence` reads the error and what it carries, its arguments, its
`reason` and its declared cause, for a timeout class, leaving out
`NewConnectionError`. It never reads `__context__`: a call made inside a handler
of an earlier silence carries that one there.

## Prevention

`tests/test_provider_no_answer.py` drives each against a real socket: never
answered, half answered, a full queue, and a refused port.
