"""Where each handle ``commit_guarded`` commits was opened, traced back through the source (R-2132).

A STATIC TRACE, read from the source and never run. From every call of
``rb_writer.commit_guarded`` it follows the handle backwards: a name to what it
was bound to, a parameter to every call that passes it, a function passed as a
callback to the call that runs it, a call to what it returns or yields, an
attribute to the field a constructor was given or the assignment that set it,
until it reaches ``rb_writer.open_db``. Each open is judged: write intent is
``require_closed=True``, the literal or a parameter a caller set to it. A
branch on a parameter the caller set is followed the way the caller set it, so
a handle opened to read in the other branch is not blamed on a write.

WHAT IT CANNOT FOLLOW IT SAYS, never guesses: an open whose intent is decided
at run time, a function named through a value, a parameter nothing passes.
Each is an ``Unfollowed`` with its reason, and the guard holds the set of them
to the one its test declares, so a new commit that cannot be followed is asked
about rather than passed.
"""

from __future__ import annotations

import ast
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

WRITER = "cratekit.core.rb_writer"
OPEN = (WRITER, "open_db")
COMMIT = (WRITER, "commit_guarded")
_FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
_DEFINITION = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
#: How far one trace follows before it says so; the deepest path in ``src`` is under ten.
DEPTH = 24
#: The value a name has when no caller fixed it.
UNKNOWN = object()


@dataclass(frozen=True)
class Open:
    """One open a commit's handle can come from, and whether it asked to write."""

    where: str
    line: int
    write_intent: bool
    commit: str
    via: tuple[str, ...]


@dataclass(frozen=True)
class Unfollowed:
    """Where a trace stopped without reaching an open, why, and the commit it started from."""

    where: str
    reason: str
    commit: str


@dataclass
class Trace:
    """Every open reached and every end not followed, from every commit."""

    opens: list[Open] = field(default_factory=list)
    unfollowed: list[Unfollowed] = field(default_factory=list)

    def without_intent(self) -> list[Open]:
        return [found for found in self.opens if not found.write_intent]


class Source:
    """Every module under one source root, parsed once, with its imports and top level definitions.

    ``texts`` adds modules by dotted name, so a test plants a caller without a file.
    """

    def __init__(self, root: Path, texts: dict[str, str] | None = None) -> None:
        self.trees: dict[str, ast.Module] = {}
        self.packages: dict[str, str] = {}
        for path in sorted(root.rglob("*.py")):
            parts = list(path.relative_to(root).with_suffix("").parts)
            package = ".".join(parts[:-1])
            if parts[-1] == "__init__":
                parts = parts[:-1]
            self._add(".".join(parts), package, path.read_text(encoding="utf-8"))
        for name, text in (texts or {}).items():
            self._add(name, name.rpartition(".")[0], text)
        self.parent: dict[ast.AST, ast.AST] = {}
        self.module_of: dict[ast.AST, str] = {}
        for name, tree in self.trees.items():
            for node in ast.walk(tree):
                self.module_of[node] = name
                for child in ast.iter_child_nodes(node):
                    self.parent[child] = node
        self.defined: dict[str, dict[str, ast.AST]] = {}
        for name, tree in self.trees.items():
            top = {node.name: node for node in tree.body if isinstance(node, _DEFINITION)}
            for owner in [node for node in tree.body if isinstance(node, ast.ClassDef)]:
                for method in owner.body:
                    if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        top[f"{owner.name}.{method.name}"] = method
            self.defined[name] = top
        self.imports = {name: self._imports(name, tree) for name, tree in self.trees.items()}
        self.calls: dict[tuple[str, str], list[ast.Call]] = defaultdict(list)
        self.passed: dict[tuple[str, str], list[ast.AST]] = defaultdict(list)
        for name, tree in self.trees.items():
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                named = self.resolve(name, node.func)
                if named is not None:
                    self.calls[named].append(node)
                for argument in [*node.args, *(k.value for k in node.keywords)]:
                    target = self.resolve(name, argument)
                    if target is not None:
                        self.passed[target].append(argument)

    def _add(self, name: str, package: str, text: str) -> None:
        self.trees[name] = ast.parse(text)
        self.packages[name] = package

    def _imports(
        self, module: str, tree: ast.Module
    ) -> tuple[dict[str, str], dict[str, tuple[str, str]]]:
        """The names a module bound: to a module, and to a module's attribute."""
        modules: dict[str, str] = {}
        attributes: dict[str, tuple[str, str]] = {}
        package = self.packages[module]
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.asname:
                        modules[alias.asname] = alias.name
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    parts = package.split(".")
                    parts = parts[: len(parts) - (node.level - 1)]
                    base = ".".join(parts + ([node.module] if node.module else []))
                for alias in node.names:
                    full = f"{base}.{alias.name}"
                    if full in self.trees:
                        modules[alias.asname or alias.name] = full
                    else:
                        attributes[alias.asname or alias.name] = (base, alias.name)
        return modules, attributes

    def resolve(self, module: str, node: ast.AST) -> tuple[str, str] | None:
        """The top level function or class ``node`` names in ``module``, or None."""
        if isinstance(node, ast.Name):
            return self._named(module, node.id)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            target = self.imports[module][0].get(node.value.id)
            if target is not None:
                return self._named(target, node.attr)
        if isinstance(node, ast.Attribute):
            owner = self.resolve(module, node.value)
            if owner is not None and isinstance(self.definition(owner), ast.ClassDef):
                return self._named(owner[0], f"{owner[1]}.{node.attr}")
        return None

    def _named(self, module: str, name: str, hops: int = 0) -> tuple[str, str] | None:
        """``name`` as ``module`` binds it: defined there, or imported there from where it is."""
        if name in self.defined.get(module, {}):
            return (module, name)
        base, attr = self.imports.get(module, ({}, {}))[1].get(name, ("", ""))
        if base in self.trees and hops < 4:
            return self._named(base, attr, hops + 1)
        return None

    def where(self, node: ast.AST) -> str:
        """``module:Class.function`` for the definition ``node`` is in, so a name, never a line."""
        names = []
        scope = node if isinstance(node, _DEFINITION) else self.parent.get(node)
        while scope is not None:
            if isinstance(scope, _DEFINITION):
                names.append(scope.name)
            elif isinstance(scope, ast.Lambda):
                names.append("<lambda>")
            scope = self.parent.get(scope)
        return f"{self.module_of[node]}:{'.'.join(reversed(names))}"

    def definition(self, named: tuple[str, str]) -> ast.AST:
        return self.defined[named[0]][named[1]]

    def enclosing(self, node: ast.AST, kinds: tuple[type, ...] = _FUNCTION) -> Any:
        """The nearest ``kinds`` node ``node`` is in, or None."""
        node = self.parent.get(node)
        while node is not None and not isinstance(node, kinds):
            node = self.parent.get(node)
        return node

    def own(self, scope: ast.AST) -> Iterator[ast.AST]:
        """Every node in ``scope`` that is not inside a function nested in it."""
        todo = list(ast.iter_child_nodes(scope))
        while todo:
            node = todo.pop()
            yield node
            if not isinstance(node, _FUNCTION):
                todo.extend(ast.iter_child_nodes(node))


def _positional(scope: ast.AST) -> list[str]:
    """A function's positional parameters as a call fills them, or a class's fields in order."""
    if isinstance(scope, ast.ClassDef):
        init = next(
            (n for n in scope.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"),
            None,
        )
        if init is not None:
            return _positional(init)[1:]
        return [
            n.target.id
            for n in scope.body
            if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)
        ]
    arguments = scope.args
    names = [a.arg for a in [*arguments.posonlyargs, *arguments.args]]
    return names[1:] if names[:1] in (["self"], ["cls"]) else names


def _parameters(scope: ast.AST) -> list[str]:
    if isinstance(scope, ast.ClassDef):
        return _positional(scope)
    return [*_positional(scope), *(a.arg for a in scope.args.kwonlyargs)]


def _default(scope: ast.AST, name: str) -> ast.AST | None:
    if isinstance(scope, ast.ClassDef):
        for node in scope.body:
            if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", None) == name:
                return node.value
        return None
    arguments = scope.args
    positional = [*arguments.posonlyargs, *arguments.args]
    tail = positional[len(positional) - len(arguments.defaults):]
    defaults = {a.arg: v for a, v in zip(tail, arguments.defaults)}
    for arg, value in zip(arguments.kwonlyargs, arguments.kw_defaults):
        if value is not None:
            defaults[arg.arg] = value
    return defaults.get(name)


def _argument(call: ast.Call, scope: ast.AST, name: str) -> ast.AST | None:
    """What ``call`` passes for ``scope``'s parameter ``name``, else its default, else None."""
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    positional = _positional(scope)
    if name in positional:
        index = positional.index(name)
        before = call.args[: index + 1]
        if index < len(call.args) and not any(isinstance(a, ast.Starred) for a in before):
            return call.args[index]
    return _default(scope, name)


def _qualified(source: Source, scope: ast.AST) -> str:
    """``name`` for a top level function, ``Class.name`` for a method of a top level class."""
    owner = source.parent.get(scope)
    if isinstance(owner, ast.ClassDef):
        return f"{owner.name}.{scope.name}"
    return scope.name


def _reaching(owner: ast.ClassDef, method: str) -> set[str]:
    """The methods of ``owner`` that are ``method`` or reach it through ``self.<name>(...)``."""
    calls = {
        node.name: {
            found.func.attr
            for found in ast.walk(node)
            if isinstance(found, ast.Call)
            and isinstance(found.func, ast.Attribute)
            and isinstance(found.func.value, ast.Name)
            and found.func.value.id == "self"
        }
        for node in owner.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    reaching = {method}
    grew = True
    while grew:
        grew = False
        for name, called in calls.items():
            if name not in reaching and called & reaching:
                reaching.add(name)
                grew = True
    return reaching


#: A name a target does not bind.
_NOWHERE = object()


def _place(target: ast.AST, name: str) -> Any:
    """None when ``target`` is ``name``, its index when a flat tuple unpacks it there, else ``_NOWHERE``."""
    if isinstance(target, ast.Name):
        return None if target.id == name else _NOWHERE
    if isinstance(target, (ast.Tuple, ast.List)):
        for index, element in enumerate(target.elts):
            if isinstance(element, ast.Name) and element.id == name:
                return index
    return _NOWHERE


def _value(node: ast.AST | None, env: dict[str, Any]) -> Any:
    """What ``node`` is, a literal or a parameter the caller fixed, else ``UNKNOWN``."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return env.get(node.id, UNKNOWN)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        value = _value(node.operand, env)
        return UNKNOWN if value is UNKNOWN else not value
    return UNKNOWN


class Tracer:
    """One walk back from every commit; :meth:`run` answers the whole :class:`Trace`."""

    def __init__(self, source: Source) -> None:
        self.source = source
        self.trace = Trace()

    def run(self) -> Trace:
        for call in self.source.calls.get(COMMIT, []):
            commit = self.source.where(call)
            handle = call.args[0] if call.args else next(
                (k.value for k in call.keywords if k.arg == "db"), None
            )
            if handle is None:
                self._stop(call, "the commit names no handle", commit)
                continue
            self._expr(handle, {}, None, commit, (commit,), 0)
        return self.trace

    def _stop(self, node: ast.AST, reason: str, commit: str) -> None:
        self.trace.unfollowed.append(Unfollowed(self.source.where(node), reason, commit))

    def _expr(self, node, env, select, commit, via, depth) -> None:
        """Follow ``node`` (its attribute ``select`` when one is pending) to its opens."""
        if depth > DEPTH:
            self._stop(node, "the trace is deeper than it follows", commit)
        elif isinstance(node, ast.IfExp):
            self._expr(node.body, env, select, commit, via, depth + 1)
            self._expr(node.orelse, env, select, commit, via, depth + 1)
        elif isinstance(node, ast.Tuple) and isinstance(select, int):
            if select < len(node.elts):
                self._expr(node.elts[select], env, None, commit, via, depth + 1)
            else:
                self._stop(node, f"a tuple of {len(node.elts)} unpacked past its end", commit)
        elif isinstance(node, ast.Call):
            self._call(node, env, select, commit, via, depth)
        elif isinstance(node, ast.Name):
            self._name(node, env, select, commit, via, depth)
        elif isinstance(node, ast.Attribute) and select is None:
            self._attribute(node, env, commit, via, depth)
        elif not (isinstance(node, ast.Constant) and node.value is None):
            self._stop(node, f"a handle carried as {ast.unparse(node)}", commit)

    def _call(self, call, env, select, commit, via, depth) -> None:
        module = self.source.module_of[call]
        named = self.source.resolve(module, call.func)
        if named == OPEN and select is None:
            intent = _argument(call, OPEN_SCOPE, "require_closed")
            value = _value(intent, env) if intent is not None else False
            if value is UNKNOWN:
                self._stop(call, f"an open whose intent is decided at run time: {ast.unparse(intent)}", commit)
            else:
                self.trace.opens.append(Open(self.source.where(call), call.lineno, value is True, commit, via))
            return
        if named is None or named == OPEN:
            self._stop(call, f"a call the trace cannot name: {ast.unparse(call.func)}", commit)
            return
        scope = self.source.definition(named)
        step = (*via, f"{named[0]}.{named[1]}")
        if isinstance(scope, ast.ClassDef):
            given = _argument(call, scope, select) if isinstance(select, str) else None
            if given is None:
                self._stop(call, f"{named[1]} is given no {select}", commit)
            else:
                self._expr(given, env, None, commit, step, depth + 1)
            return
        inner = {}
        for name in _parameters(scope):
            given = _argument(call, scope, name)
            value = _value(given, env) if given is not None else UNKNOWN
            if value is not UNKNOWN:
                inner[name] = value
        returned = [
            node.value
            for node in self.source.own(scope)
            if isinstance(node, (ast.Return, ast.Yield)) and node.value is not None
            and self._reached(node, scope, inner)
        ]
        if not returned:
            self._stop(call, f"{named[0]}.{named[1]} gives back no handle", commit)
        for value in returned:
            self._expr(value, inner, select, commit, step, depth + 1)

    def _reached(self, node, scope, env) -> bool:
        """False when ``node`` sits in a branch the values in ``env`` rule out."""
        child, parent = node, self.source.parent.get(node)
        while parent is not None and parent is not scope:
            if isinstance(parent, ast.If):
                value = _value(parent.test, env)
                if value is not UNKNOWN:
                    if child in parent.body and not value:
                        return False
                    if child in parent.orelse and value:
                        return False
            child, parent = parent, self.source.parent.get(parent)
        return True

    def _attribute(self, node, env, commit, via, depth) -> None:
        """``self.x`` to what set it or the field the constructor was given; ``obj.x`` through ``obj``."""
        base = node.value
        scope = self.source.enclosing(node)
        if not (isinstance(base, ast.Name) and base.id == "self" and scope is not None):
            self._expr(base, env, node.attr, commit, via, depth + 1)
            return
        owner = self.source.enclosing(scope, (ast.ClassDef,))
        if owner is None:
            self._stop(node, "self outside a class", commit)
            return
        followed = False
        for method in owner.body:
            if not isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for found in self.source.own(method):
                if isinstance(found, ast.Assign) and any(
                    isinstance(t, ast.Attribute) and t.attr == node.attr
                    and isinstance(t.value, ast.Name) and t.value.id == "self"
                    for t in found.targets
                ):
                    self._expr(found.value, {}, None, commit, via, depth + 1)
                    followed = True
        if node.attr in _positional(owner) and not followed:
            module = self.source.module_of[owner]
            built = [
                call
                for call in self.source.calls.get((module, owner.name), [])
                if self._may_run(call, owner, scope)
            ]
            if not built:
                self._stop(node, f"nothing in the source builds {owner.name}", commit)
            for call in built:
                self._call(call, {}, node.attr, commit, via, depth + 1)
            followed = True
        if not followed:
            self._stop(node, f"nothing sets {owner.name}.{node.attr}", commit)

    def _may_run(self, built: ast.Call, owner: ast.ClassDef, method: ast.AST) -> bool:
        """False only when the object ``built`` makes is named and only ever asked methods that never reach ``method``.

        So a check that builds the object a write also builds, and never asks it
        to write, is not blamed for the write's handle. Anything else (the object
        passed on, returned, kept) may run it.
        """
        parent = self.source.parent.get(built)
        if not (isinstance(parent, ast.Assign) and len(parent.targets) == 1):
            return True
        target = parent.targets[0]
        scope = self.source.enclosing(built)
        if not isinstance(target, ast.Name) or scope is None:
            return True
        reaching = _reaching(owner, getattr(method, "name", ""))
        for found in self.source.own(scope):
            if not (isinstance(found, ast.Name) and found.id == target.id) or found is target:
                continue
            used = self.source.parent.get(found)
            called = self.source.parent.get(used)
            if not (
                isinstance(used, ast.Attribute)
                and isinstance(called, ast.Call)
                and called.func is used
                and used.attr not in reaching
            ):
                return True
        return False

    def _name(self, node, env, select, commit, via, depth) -> None:
        scope = self.source.enclosing(node)
        if scope is None:
            self._stop(node, f"a module level name: {node.id}", commit)
            return
        bound = False
        for found in self.source.own(scope):
            if isinstance(found, ast.Assign):
                targets, value = found.targets, found.value
            elif isinstance(found, ast.withitem) and found.optional_vars is not None:
                targets, value = [found.optional_vars], found.context_expr
            else:
                continue
            for target in targets:
                place = _place(target, node.id)
                if place is _NOWHERE:
                    continue
                bound = True
                if not self._reached(found, scope, env):
                    continue
                if place is None:
                    self._expr(value, env, select, commit, via, depth + 1)
                elif select is None:
                    self._expr(value, env, place, commit, via, depth + 1)
                else:
                    self._stop(found, f"{node.id} unpacked and then selected", commit)
        if bound:
            return
        if node.id not in _parameters(scope):
            self._stop(node, f"a name the trace cannot bind: {node.id}", commit)
            return
        for call in self._callers(scope, commit):
            given = _argument(call, scope, node.id)
            if given is None:
                self._stop(call, f"a call that passes no {node.id}", commit)
                continue
            step = (*via, f"{self.source.module_of[call]}:{call.lineno}")
            self._expr(given, {}, select, commit, step, depth + 1)

    def _callers(self, scope, commit) -> list[ast.Call]:
        """Every call that runs ``scope``: by its name, or as a callback it was passed as."""
        module = self.source.module_of[scope]
        callers: list[ast.Call] = []
        owner = self.source.enclosing(scope)
        if isinstance(scope, ast.Lambda):
            return self._run_by(scope) or self._none_runs(scope, commit)
        if owner is not None:
            for found in self.source.own(owner):
                if isinstance(found, ast.Name) and found.id == scope.name:
                    parent = self.source.parent.get(found)
                    if isinstance(parent, ast.Call) and parent.func is found:
                        callers.append(parent)
                    else:
                        callers += self._run_by(found)
            return callers or self._none_runs(scope, commit)
        key = (module, _qualified(self.source, scope))
        callers += self.source.calls.get(key, [])
        for ref in self.source.passed.get(key, []):
            callers += self._run_by(ref)
        built = self.source.parent.get(scope)
        if scope.name == "__init__" and isinstance(built, ast.ClassDef):
            callers += self.source.calls.get((module, built.name), [])
            callers += [
                found for found in ast.walk(built)
                if isinstance(found, ast.Call) and isinstance(found.func, ast.Name)
                and found.func.id == "cls"
            ]
        return callers or self._none_runs(scope, commit)

    def _none_runs(self, scope, commit) -> list[ast.Call]:
        self._stop(scope, f"nothing in the source runs {getattr(scope, 'name', 'a lambda')}", commit)
        return []

    def _run_by(self, ref: ast.AST) -> list[ast.Call]:
        """The calls that run a function passed as an argument, inside the function it was passed to."""
        call = self.source.parent.get(ref)
        keyword = None
        if isinstance(call, ast.keyword):
            keyword, call = call.arg, self.source.parent.get(call)
        if not isinstance(call, ast.Call):
            return []
        named = self.source.resolve(self.source.module_of[call], call.func)
        if named is None:
            return []
        runner = self.source.definition(named)
        if isinstance(runner, ast.ClassDef):
            return []
        if keyword is None:
            positional = _positional(runner)
            index = next((i for i, a in enumerate(call.args) if a is ref), len(positional))
            if index >= len(positional):
                return []
            keyword = positional[index]
        return [
            node
            for node in self.source.own(runner)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == keyword
        ]


#: ``open_db``'s signature as the trace reads it: ``require_closed`` is keyword only, default False.
OPEN_SCOPE = ast.parse("def open_db(path=None, *, require_closed=False): pass").body[0]


def trace(root: Path, texts: dict[str, str] | None = None) -> Trace:
    """Trace every commit under ``root``, with ``texts`` added as modules by dotted name."""
    return Tracer(Source(root, texts)).run()
