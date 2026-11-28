"""Static dead-code analysis for Code Necromancer, built on the stdlib ``ast`` module."""
import ast

UNUSED_FUNCTION = "unused_function"
UNUSED_IMPORT = "unused_import"
UNREACHABLE_CODE = "unreachable_code"


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _is_dunder(name: str) -> bool:
    return len(name) > 4 and name.startswith("__") and name.endswith("__")


def _node_start_line(node: ast.AST) -> int:
    """First source line of a node, including any decorators."""
    start = node.lineno
    for deco in getattr(node, "decorator_list", []):
        start = min(start, deco.lineno)
    return start


def make_issue(issue_type: str, name: str, start_line: int, end_line: int,
               source_lines: list) -> dict:
    """Build an Issue dict per the design data model."""
    return {
        "id": f"{issue_type}:{name}:{start_line}",
        "type": issue_type,
        "name": name,
        "start_line": start_line,
        "end_line": end_line,
        "line_count": end_line - start_line + 1,
        "snippet": "".join(source_lines[start_line - 1:end_line]),
    }


# --------------------------------------------------------------------------
# Reference collector
# --------------------------------------------------------------------------

def collect_references(tree: ast.AST) -> set:
    """Return every name that is loaded, accessed as an attribute, or called."""
    referenced = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            referenced.add(node.id)
        elif isinstance(node, ast.Attribute):
            referenced.add(node.attr)
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                referenced.add(func.id)
            elif isinstance(func, ast.Attribute):
                referenced.add(func.attr)
    return referenced


# --------------------------------------------------------------------------
# Detectors (each returns a list of Issue dicts)
# --------------------------------------------------------------------------

def _has_route_decorator(node) -> bool:
    for deco in node.decorator_list:
        target = deco.func if isinstance(deco, ast.Call) else deco
        if isinstance(target, ast.Attribute) and target.attr == "route":
            return True
        if isinstance(target, ast.Name) and target.id == "route":
            return True
    return False


def detect_unused_functions(tree: ast.Module, referenced: set,
                            source_lines: list) -> list:
    issues = []
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name in referenced or _is_dunder(node.name):
            continue
        if _has_route_decorator(node):
            continue
        issues.append(make_issue(
            UNUSED_FUNCTION, node.name,
            _node_start_line(node), node.end_lineno, source_lines))
    return issues


def detect_unused_imports(tree: ast.Module, referenced: set,
                          source_lines: list) -> list:
    issues = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            continue
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        unused = []
        for alias in node.names:
            if alias.name == "*":
                continue
            if alias.asname:
                effective = alias.asname
            else:
                effective = alias.name.split(".")[0]
            if effective not in referenced and effective not in unused:
                unused.append(effective)
        if unused:
            issues.append(make_issue(
                UNUSED_IMPORT, ", ".join(unused),
                node.lineno, node.end_lineno, source_lines))
    return issues


_TERMINATORS = (ast.Return, ast.Raise, ast.Break, ast.Continue)
_STMT_LIST_FIELDS = ("body", "orelse", "finalbody")


def detect_unreachable_code(tree: ast.Module, referenced: set,
                            source_lines: list) -> list:
    issues = []
    for node in ast.walk(tree):
        for field in _STMT_LIST_FIELDS:
            stmts = getattr(node, field, None)
            if not isinstance(stmts, list) or not stmts:
                continue
            if not all(isinstance(s, ast.stmt) for s in stmts):
                continue
            for idx, stmt in enumerate(stmts):
                if isinstance(stmt, _TERMINATORS):
                    rest = stmts[idx + 1:]
                    if rest:
                        issues.append(make_issue(
                            UNREACHABLE_CODE, "unreachable block",
                            _node_start_line(rest[0]), rest[-1].end_lineno,
                            source_lines))
                    break
    return issues


DETECTORS = [detect_unused_functions, detect_unused_imports,
             detect_unreachable_code]


def _drop_contained(issues: list) -> list:
    """Drop issues whose line range lies inside another issue's range.

    For identical ranges the earlier issue in ``issues`` wins. This keeps
    ``total_dead_lines`` from counting the same line twice.
    """
    kept = []
    for i, a in enumerate(issues):
        contained = False
        for j, b in enumerate(issues):
            if i == j:
                continue
            if b["start_line"] <= a["start_line"] and a["end_line"] <= b["end_line"]:
                same = (b["start_line"] == a["start_line"]
                        and b["end_line"] == a["end_line"])
                if not same or j < i:
                    contained = True
                    break
        if not contained:
            kept.append(a)
    return kept


# --------------------------------------------------------------------------
# Public entry point
# --------------------------------------------------------------------------

def analyze(code: str) -> dict:
    """Analyze Python source and return issues plus a summary.

    Raises SyntaxError if ``code`` cannot be parsed.
    """
    tree = ast.parse(code)
    source_lines = code.splitlines(keepends=True)
    referenced = collect_references(tree)

    issues = []
    for detector in DETECTORS:
        issues.extend(detector(tree, referenced, source_lines))
    issues = _drop_contained(issues)
    issues.sort(key=lambda i: (i["start_line"], i["id"]))

    return {
        "issues": issues,
        "summary": {
            "total_dead_lines": sum(i["line_count"] for i in issues),
            "total_issues": len(issues),
        },
    }
