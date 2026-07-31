from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "appendices"
SCAN_ROOTS = (ROOT / "src", ROOT / "scripts", ROOT / "logger")


@dataclass(frozen=True)
class Decision:
    path: Path
    line: int
    scope: str
    kind: str
    condition: str
    true_action: str
    false_action: str
    note: str


def _one_line(value: str, limit: int = 240) -> str:
    value = " ".join(value.replace("\r", " ").replace("\n", " ").split())
    return value if len(value) <= limit else value[: limit - 3] + "..."


def _source(source: str, node: ast.AST) -> str:
    value = ast.get_source_segment(source, node)
    if value:
        return _one_line(value)
    try:
        return _one_line(ast.unparse(node))
    except Exception:
        return node.__class__.__name__


def _target_name(node: ast.AST) -> str:
    try:
        return _one_line(ast.unparse(node), 100)
    except Exception:
        return node.__class__.__name__


def _statement_summary(statement: ast.stmt, source: str) -> str:
    if isinstance(statement, ast.Return):
        return "return " + (_source(source, statement.value) if statement.value else "without a value")
    if isinstance(statement, ast.Raise):
        return "raise " + (_source(source, statement.exc) if statement.exc else "the active exception")
    if isinstance(statement, ast.Assign):
        targets = ", ".join(_target_name(value) for value in statement.targets)
        return f"set {targets} = {_source(source, statement.value)}"
    if isinstance(statement, ast.AnnAssign):
        value = _source(source, statement.value) if statement.value else "an annotation only"
        return f"set {_target_name(statement.target)} = {value}"
    if isinstance(statement, ast.AugAssign):
        return f"update {_target_name(statement.target)} using {_source(source, statement)}"
    if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
        return "call " + _source(source, statement.value)
    if isinstance(statement, ast.Break):
        return "stop the current loop"
    if isinstance(statement, ast.Continue):
        return "skip to the next loop item"
    if isinstance(statement, ast.If):
        return "evaluate a nested if decision"
    if isinstance(statement, ast.For):
        return "iterate with " + _source(source, statement.target)
    if isinstance(statement, ast.While):
        return "repeat while " + _source(source, statement.test)
    if isinstance(statement, ast.With):
        return "enter a context-managed operation"
    if isinstance(statement, ast.Try):
        return "enter a protected operation with exception handling"
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return f"define {statement.__class__.__name__.replace('Def', '').lower()} {statement.name}"
    return _source(source, statement)


def _block_summary(statements: list[ast.stmt], source: str) -> str:
    if not statements:
        return "do nothing"
    values = [_statement_summary(statement, source) for statement in statements[:3]]
    if len(statements) > 3:
        values.append(f"then {len(statements) - 3} more statement(s)")
    return "; ".join(values)


def _teaching_note(condition: str, true_action: str, false_action: str) -> str:
    text = f"{condition} {true_action} {false_action}".lower()
    if "raise " in text:
        return "Validation/fail-fast branch: invalid or incompatible state is rejected explicitly."
    if "cache" in text or "cached" in text:
        return "Cache branch: decides whether stored work can be reused or fresh work is required."
    if "exists" in text or "missing" in text or "not found" in text:
        return "Availability branch: handles a missing file, artifact, record, or optional dependency."
    if "seed" in text:
        return "Entity-linking branch: changes behavior according to whether an exact graph seed is available."
    if "capsule" in text:
        return "Capsule branch: controls construction, selection, compatibility, or fallback behavior."
    if "len(" in text or "limit" in text or "max_" in text or "min_" in text:
        return "Budget/bounds branch: keeps work, memory, or output within a configured limit."
    if "isinstance" in text:
        return "Input-shape branch: normalizes more than one supported representation."
    if "config" in text or "enabled" in text or "mode" in text:
        return "Configuration branch: selects behavior requested by runtime settings."
    if "none" in text or "not " in condition.lower() or "empty" in text:
        return "Missing/empty-value branch: supplies a default, skips unavailable work, or returns an empty result."
    return "Control-flow branch: selects one of the documented runtime paths."


class ScopeVisitor(ast.NodeVisitor):
    def __init__(self, path: Path, source: str) -> None:
        self.path = path
        self.source = source
        self.scope: list[str] = ["module"]
        self.decisions: list[Decision] = []

    def _scope_name(self) -> str:
        return ".".join(self.scope)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_If(self, node: ast.If) -> None:
        condition = _source(self.source, node.test)
        true_action = _block_summary(node.body, self.source)
        false_action = (
            _block_summary(node.orelse, self.source)
            if node.orelse
            else "no explicit else; continue with the statement after this if"
        )
        self.decisions.append(
            Decision(
                self.path,
                node.lineno,
                self._scope_name(),
                "if/elif",
                condition,
                true_action,
                false_action,
                _teaching_note(condition, true_action, false_action),
            )
        )
        self.generic_visit(node)

    def visit_IfExp(self, node: ast.IfExp) -> None:
        condition = _source(self.source, node.test)
        true_action = "produce " + _source(self.source, node.body)
        false_action = "produce " + _source(self.source, node.orelse)
        self.decisions.append(
            Decision(
                self.path,
                node.lineno,
                self._scope_name(),
                "conditional expression",
                condition,
                true_action,
                false_action,
                _teaching_note(condition, true_action, false_action),
            )
        )
        self.generic_visit(node)

    def visit_Assert(self, node: ast.Assert) -> None:
        condition = _source(self.source, node.test)
        failure = "raise AssertionError"
        if node.msg:
            failure += " with " + _source(self.source, node.msg)
        self.decisions.append(
            Decision(
                self.path,
                node.lineno,
                self._scope_name(),
                "assert",
                condition,
                "continue",
                failure,
                "Invariant branch: documents a condition the code assumes must remain true.",
            )
        )
        self.generic_visit(node)

    def visit_Try(self, node: ast.Try) -> None:
        handlers = []
        for handler in node.handlers:
            kind = _source(self.source, handler.type) if handler.type else "any exception"
            handlers.append(f"on {kind}: {_block_summary(handler.body, self.source)}")
        false_action = "; ".join(handlers) if handlers else "propagate any exception"
        if node.orelse:
            false_action += "; if no exception: " + _block_summary(node.orelse, self.source)
        if node.finalbody:
            false_action += "; always: " + _block_summary(node.finalbody, self.source)
        self.decisions.append(
            Decision(
                self.path,
                node.lineno,
                self._scope_name(),
                "try/except",
                "the protected operation completes without a handled exception",
                _block_summary(node.body, self.source),
                false_action,
                "Failure-handling branch: states the recovery, translation, cleanup, or propagation behavior.",
            )
        )
        self.generic_visit(node)

    def visit_Match(self, node: ast.Match) -> None:
        actions = []
        for case in node.cases:
            actions.append(
                f"case {_source(self.source, case.pattern)}: "
                f"{_block_summary(case.body, self.source)}"
            )
        self.decisions.append(
            Decision(
                self.path,
                node.lineno,
                self._scope_name(),
                "match/case",
                _source(self.source, node.subject),
                "; ".join(actions),
                "no case action unless a wildcard case is present",
                "Pattern-selection branch: dispatches behavior from the value's shape or identity.",
            )
        )
        self.generic_visit(node)


def _runtime_python_files() -> list[Path]:
    files: list[Path] = []
    for root in SCAN_ROOTS:
        files.extend(path for path in root.rglob("*.py") if "__pycache__" not in path.parts)
    return sorted(set(files))


def _collect_decisions() -> list[Decision]:
    result: list[Decision] = []
    for path in _runtime_python_files():
        source = path.read_text(encoding="utf-8")
        visitor = ScopeVisitor(path.relative_to(ROOT), source)
        visitor.visit(ast.parse(source))
        result.extend(visitor.decisions)
    return sorted(result, key=lambda value: (value.path.as_posix(), value.line, value.kind))


def _render_branch_atlas(decisions: list[Decision]) -> str:
    by_file: dict[Path, list[Decision]] = {}
    for decision in decisions:
        by_file.setdefault(decision.path, []).append(decision)
    lines = [
        "# Runtime Branch Atlas",
        "",
        "This appendix is generated from the Python abstract syntax tree by",
        "`python scripts/build_documentation_indexes.py`. It covers explicit `if`/`elif`,",
        "conditional expressions, `try`/`except`, `match`, and `assert` decisions in",
        "`src/`, `scripts/`, and `logger/`. Tests and notebook JSON are intentionally",
        "excluded because this is an atlas of shipped runtime and experiment behavior.",
        "",
        f"Generated decisions: **{len(decisions)}** across **{len(by_file)}** files.",
        "",
        "How to read an entry:",
        "",
        "- **When** is the condition checked by the code.",
        "- **True/success path** is what the branch begins doing when the condition holds.",
        "- **False/failure path** is the explicit `else`, exception handler, or fall-through.",
        "- The action summary shows the first few statements; use the linked file and line",
        "  for the complete implementation.",
        "",
    ]
    for path, values in by_file.items():
        lines.extend([f"## `{path.as_posix()}`", "", f"Decisions in file: {len(values)}.", ""])
        for number, value in enumerate(values, start=1):
            source_link = f"../../{value.path.as_posix()}#L{value.line}"
            lines.extend(
                [
                    (
                        f"### {number}. Line {value.line} - {value.kind} in "
                        f"`{value.scope}` ([source]({source_link}))"
                    ),
                    "",
                    f"- **When:** `{value.condition}`",
                    f"- **True/success path:** {value.true_action}",
                    f"- **False/failure path:** {value.false_action}",
                    f"- **Why it exists:** {value.note}",
                    "",
                ]
            )
    return "\n".join(lines).rstrip() + "\n"


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    try:
        return _one_line(ast.unparse(node.args), 220)
    except Exception:
        return "..."


def _render_symbol_index() -> str:
    lines = [
        "# Code Symbol Index",
        "",
        "Generated from runtime Python files. This is the quick map from a name used in",
        "the handbook to the exact implementation location.",
        "",
    ]
    for path in _runtime_python_files():
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        symbols: list[tuple[int, str, str, str]] = []
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                symbols.append(
                    (node.lineno, "class", node.name, ast.get_docstring(node) or "")
                )
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        symbols.append(
                            (
                                child.lineno,
                                "method",
                                f"{node.name}.{child.name}({_signature(child)})",
                                ast.get_docstring(child) or "",
                            )
                        )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                symbols.append(
                    (
                        node.lineno,
                        "function",
                        f"{node.name}({_signature(node)})",
                        ast.get_docstring(node) or "",
                    )
                )
        if not symbols:
            continue
        lines.extend([f"## `{path.relative_to(ROOT).as_posix()}`", ""])
        lines.extend(
            [
                "| Line | Kind | Symbol | Purpose from docstring |",
                "|---:|---|---|---|",
            ]
        )
        for line, kind, name, docstring in symbols:
            purpose = _one_line(docstring.split("\n\n", 1)[0] if docstring else "No docstring.", 180)
            purpose = purpose.replace("|", "\\|")
            lines.append(f"| {line} | {kind} | `{name}` | {purpose} |")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    decisions = _collect_decisions()
    (OUTPUT / "branch-atlas.md").write_text(
        _render_branch_atlas(decisions),
        encoding="utf-8",
        newline="\n",
    )
    (OUTPUT / "symbol-index.md").write_text(
        _render_symbol_index(),
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"Wrote {len(decisions)} decisions to docs/appendices/branch-atlas.md "
        "and refreshed docs/appendices/symbol-index.md"
    )


if __name__ == "__main__":
    main()
