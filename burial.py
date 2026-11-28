"""Burial engine for Code Necromancer: removes selected dead-code line ranges."""
from analyzer import analyze

_MAX_BLANK_RUN = 2


def _merge_ranges(ranges: list) -> list:
    """Merge overlapping or adjacent inclusive (start, end) line ranges."""
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(s, e) for s, e in merged]


def _is_blank(line: str) -> bool:
    return line.strip() == ""


def bury(code: str, issue_ids: list) -> dict:
    """Remove the issues named by ``issue_ids`` from ``code``.

    Unrecognised IDs are ignored. With no IDs, ``code`` is returned unchanged.
    Raises SyntaxError (from the analyzer) if ``code`` cannot be parsed and
    there are IDs to resolve.
    """
    if not issue_ids:
        return {"cleaned_code": code}

    wanted = set(issue_ids)
    issues = analyze(code)["issues"]
    ranges = [(i["start_line"], i["end_line"]) for i in issues if i["id"] in wanted]
    if not ranges:
        return {"cleaned_code": code}

    merged = _merge_ranges(ranges)
    lines = code.splitlines(keepends=True)

    deleted = set()
    for start, end in merged:
        deleted.update(range(start, end + 1))

    out = []
    run = []          # current run of consecutive kept blank lines
    touched = False   # whether a removal borders/occurs inside the current run
    gap = False       # a removal happened since the last kept line

    def flush():
        nonlocal run, touched
        if touched and len(run) > _MAX_BLANK_RUN:
            run = run[:_MAX_BLANK_RUN]
        out.extend(run)
        run = []
        touched = False

    for lineno, line in enumerate(lines, start=1):
        if lineno in deleted:
            gap = True
            continue
        if _is_blank(line):
            if not run:
                touched = gap
            elif gap:
                touched = True
            run.append(line)
        else:
            if run and gap:
                touched = True
            flush()
            out.append(line)
        gap = False
    flush()

    return {"cleaned_code": "".join(out)}
