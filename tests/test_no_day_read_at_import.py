"""No test module reads the day or the time once, at import (U1175).

A module level ``TODAY = hand_marks.stamp(date.today())`` is read when the
module is collected, and the write it checks reads the day again later, so a
run crossing midnight compares two days: the nightly macOS run of 2026-12-11
failed two energy tests with ``'2026-12-12' != '2026-12-11'``. A test reads the
day at use, or through a pin such as ``tests/_today.py``.

What runs at import is every module level statement, a class body, and a
function's decorators and defaults; a function's own body is read at use.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent

#: The clock reads refused at import, by the class they are called on.
CLOCK_READS = {"date": {"today"}, "datetime": {"today", "now", "utcnow"}}


def _bound_names(tree: ast.Module) -> tuple[dict[str, str], set[str]]:
    """The names this module bound to ``datetime.date`` and ``datetime.datetime``,
    and the names it bound to the ``datetime`` module itself."""
    classes: dict[str, str] = {}
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "datetime":
            for alias in node.names:
                if alias.name in CLOCK_READS:
                    classes[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "datetime":
                    modules.add(alias.asname or alias.name)
    return classes, modules


def _class_called_on(func: ast.expr, classes: dict[str, str], modules: set[str]) -> str | None:
    """``date`` or ``datetime`` when ``func`` is a method of that class, else None."""
    if not isinstance(func, ast.Attribute):
        return None
    owner = func.value
    if isinstance(owner, ast.Name) and owner.id in classes:
        return classes[owner.id]
    if (
        isinstance(owner, ast.Attribute) and owner.attr in CLOCK_READS
        and isinstance(owner.value, ast.Name) and owner.value.id in modules
    ):
        return owner.attr
    return None


def _run_at_import(statements: list[ast.stmt]):
    """Every node evaluated when the module is imported."""
    todo: list[ast.AST] = list(statements)
    while todo:
        node = todo.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            todo.extend(node.decorator_list)
            todo.extend(node.args.defaults)
            todo.extend(default for default in node.args.kw_defaults if default is not None)
            continue
        if isinstance(node, ast.Lambda):
            todo.extend(node.args.defaults)
            todo.extend(default for default in node.args.kw_defaults if default is not None)
            continue
        yield node
        todo.extend(ast.iter_child_nodes(node))


def day_reads_at_import(source: str) -> list[int]:
    """The lines of every ``date.today()`` or ``datetime.now()`` read at import."""
    tree = ast.parse(source)
    classes, modules = _bound_names(tree)
    found = []
    for node in _run_at_import(tree.body):
        if isinstance(node, ast.Call):
            owner = _class_called_on(node.func, classes, modules)
            if owner is not None and node.func.attr in CLOCK_READS[owner]:
                found.append(node.lineno)
    return sorted(found)


@pytest.mark.parametrize(
    "source",
    [
        "from datetime import date\nTODAY = date.today()\n",
        "from datetime import date as day\nTODAY = str(day.today())\n",
        "from datetime import datetime, timedelta\nEARLIER = datetime.now() - timedelta(hours=1)\n",
        "import datetime\nNOW = datetime.datetime.utcnow()\n",
        "import datetime as dt\nTODAY = dt.date.today()\n",
        "from datetime import date\nclass Held:\n    TODAY = date.today()\n",
        "from datetime import date\ndef f(day=date.today()):\n    return day\n",
        "\n".join([
            "from datetime import date", "import pytest",
            "@pytest.mark.parametrize('d', [date.today()])", "def test(d):", "    pass", "",
        ]),
        "from datetime import date\nif True:\n    TODAY = date.today()\n",
    ],
    ids=["plain", "aliased", "now", "module-utcnow", "module-alias", "class-body", "default",
         "decorator", "nested-block"],
)
def test_the_guard_refuses_a_clock_read_at_import(source):
    assert day_reads_at_import(source), source


@pytest.mark.parametrize(
    "source",
    [
        "from datetime import date\ndef test():\n    assert date.today()\n",
        "from datetime import date\nclass T:\n    def test(self):\n        return date.today()\n",
        "from datetime import date\nTODAY = lambda: date.today()\n",
        "from datetime import date\nDAY = date(2026, 12, 11)\n",
        "import time\nSTART = time.monotonic()\n",
        "class date:\n    @staticmethod\n    def today():\n        return 1\nX = date.today()\n",
    ],
    ids=["in-a-test", "in-a-method", "in-a-lambda", "a-fixed-day", "not-the-day", "not-datetime"],
)
def test_the_guard_passes_a_clock_read_at_use(source):
    assert day_reads_at_import(source) == [], source


def test_no_test_module_reads_the_day_at_import():
    found = {}
    for path in sorted(TESTS.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        # Every read this guard refuses is a call spelled one of these ways.
        if not any(f".{method}(" in text for method in ("today", "now", "utcnow")):
            continue
        lines = day_reads_at_import(text)
        if lines:
            found[str(path.relative_to(TESTS.parent))] = lines
    assert found == {}, f"a day or a time read at import, read it at use instead: {found}"
