---
title: "Pytest puts this checkout's src first on the path, so a base comparison through PYTHONPATH runs the branch against itself"
date: 2026-12-24
category: workflow-issues
module: "pyproject.toml, tests/"
problem_type: workflow_issue
component: test_suite
root_cause: config_error
resolution_type: workflow_improvement
applies_when:
  - "A fuzz or a new test file is run against the base's src to say what the branch changed"
symptoms:
  - "The base and the branch score the same, case for case"
  - "A test that failed before the change passes on what is called the base"
tags: [pytest, pythonpath, base-comparison, fuzz, false-green]
---

# Problem

`pyproject.toml` sets `pythonpath = ["src"]`, which pytest inserts ahead of the
`PYTHONPATH` the process was started with. `PYTHONPATH=<base>/src python -m pytest`
therefore imports the branch, while `python -c "import cratekit"` under the same
variable prints the base's path, which looks like proof.

Measured at R-3029: a fuzz of 160 scored 159 on both sides. Run on the base in
truth it scored 151.

# What works

    git archive <base> src | tar x -C <dir>
    .venv/bin/python -m pytest -o pythonpath=<dir>/src tests/test_new_file.py

Before reading any comparison, run the branch's new tests that way and see them
fail. Equal scores are the sign to look for, not a result.
