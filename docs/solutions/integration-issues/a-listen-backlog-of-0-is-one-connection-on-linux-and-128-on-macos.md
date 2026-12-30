---
title: "A listen backlog of 0 is one connection on Linux and 128 on macOS"
date: 2026-12-30
category: integration-issues
module: "tests/test_provider_no_answer.py"
problem_type: integration_issue
component: testing_framework
severity: low
root_cause: undocumented_tool_behavior
resolution_type: test_fix
applies_when:
  - "A test needs a listener that takes no more connections"
  - "A socket test is green on Linux and red on the macOS battery"
symptoms:
  - "A call meant to meet a full queue connects and then meets silence"
tags:
  - sockets
  - listen-backlog
  - macos
  - test-ground
---

# A listen backlog of 0 is one connection on Linux and 128 on macOS

## Problem

A test filled a listener's queue with `listen(0)` and four connections, then
asserted what a call says when no connection is made. On macOS the call
connected, and the test failed on the words of another case.

## Cause

Read in Apple's published kernel source (xnu 11417.101.15, macOS 15), `solisten` in `bsd/kern/uipc_socket.c`:
a backlog of 0 or less, or over the maximum, becomes the maximum, 128
unless `kern.ipc.somaxconn` was changed. A
positive one is kept as asked. Past it, a connection is dropped without a word
(`bsd/netinet/tcp_input.c`), so the caller waits, as on Linux.

Measured on Linux 6.18: 0 takes one connection, 1 takes two, 2 takes three.

## Solution

Ask for 1, never 0, and add connections until two in a
row are left waiting, since one may only have been lost, up to a
bound that fails saying the queue is not full: `full_queue` in the test file.

## Prevention

A test whose ground is a state of the operating system proves the state before
it asserts what follows from it, so another system fails on the ground and not
on the wrong words.
