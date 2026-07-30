"""
SQL complexity analyzer (POC).

Scans a directory of .sql model files and produces a heuristic time/space
complexity estimate for each one, based on static structural signals:

  - number of JOINs (chained joins fan out the intermediate row count)
  - CROSS JOIN (cartesian product)
  - correlated subqueries, and how deeply they nest (each level of nesting
    multiplies cost per outer row)
  - GROUP BY / DISTINCT / ORDER BY / window functions (sort or hash passes)
  - SELECT * with no LIMIT (memory/row-width concern, flagged separately)

This is static analysis, not a query-plan profiler: it does not know table
sizes, indexes, or the target engine's optimizer, so labels are worst-case
heuristics meant to prioritize which models deserve a human look and a real
EXPLAIN, not a guarantee of measured runtime.

Usage:
    python analyzer.py [--models-dir models] [--output complexity_report.csv] [--strict]

--strict exits with a non-zero status if any model is O(n^2) or worse, for
use as a hard CI gate. Without it, the script always exits 0 (warning-only).
"""

import argparse
import csv
import re
import sys
from pathlib import Path

KEYWORDS_NOT_ALIASES = {
    "where", "group", "order", "join", "on", "left", "right", "inner",
    "outer", "full", "cross", "using", "limit", "having", "union", "select",
    "when", "then", "else", "and", "or", "as", "set",
}

ALIAS_RE = re.compile(
    r"\b(?:from|join)\s+([a-zA-Z_][\w\.]*)\s+(?:as\s+)?([a-zA-Z_]\w*)\b",
    re.IGNORECASE,
)
REF_RE = re.compile(r"\b([a-zA-Z_]\w*)\.[a-zA-Z_]\w*\b")
CROSS_JOIN_RE = re.compile(r"\bcross\s+join\b", re.IGNORECASE)
JOIN_RE = re.compile(r"\bjoin\b", re.IGNORECASE)
GROUP_BY_RE = re.compile(r"\bgroup\s+by\b", re.IGNORECASE)
DISTINCT_RE = re.compile(r"\bdistinct\b", re.IGNORECASE)
ORDER_BY_RE = re.compile(r"\border\s+by\b", re.IGNORECASE)
WINDOW_RE = re.compile(r"\bover\s*\(", re.IGNORECASE)
SELECT_STAR_RE = re.compile(r"select\s+\*", re.IGNORECASE)
LIMIT_RE = re.compile(r"\blimit\b", re.IGNORECASE)


def strip_sql_noise(sql):
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"'(?:[^'\\]|\\.)*'", "''", sql)
    return sql


def find_paren_subqueries(text):
    """Top-level (start, end) spans in `text` for parenthesized blocks that
    open with SELECT. `end` is the index just after the matching ')'."""
    spans = []
    i, n = 0, len(text)
    while i < n:
        if text[i] == "(":
            j = i + 1
            while j < n and text[j].isspace():
                j += 1
            if text[j:j + 6].lower() == "select":
                depth = 1
                k = i + 1
                while k < n and depth > 0:
                    if text[k] == "(":
                        depth += 1
                    elif text[k] == ")":
                        depth -= 1
                    k += 1
                spans.append((i, k))
                i = k
                continue
        i += 1
    return spans


def build_tree(text, depth=0):
    node = {"text": text, "depth": depth, "children": []}
    for start, end in find_paren_subqueries(text):
        inner_text = text[start + 1:end - 1]
        child = build_tree(inner_text, depth + 1)
        child["span_in_parent"] = (start, end)
        node["children"].append(child)
    return node


def own_text(node):
    """Node text with nested subqueries blanked out, so alias/ref extraction
    only sees this query's own scope."""
    t = node["text"]
    for child in sorted(node["children"], key=lambda c: c["span_in_parent"][0], reverse=True):
        start, end = child["span_in_parent"]
        t = t[:start] + " __SUB__ " + t[end:]
    return t


def extract_aliases(text):
    aliases = set()
    for _table, alias in ALIAS_RE.findall(text):
        if alias.lower() not in KEYWORDS_NOT_ALIASES:
            aliases.add(alias.lower())
    return aliases


def extract_refs(text):
    return {ref.lower() for ref in REF_RE.findall(text)}


def annotate_correlation(node, ancestor_aliases):
    ot = own_text(node)
    own_aliases = extract_aliases(ot)
    refs = extract_refs(ot)
    node["own_aliases"] = own_aliases
    node["correlated"] = any(r in ancestor_aliases and r not in own_aliases for r in refs)
    child_scope = ancestor_aliases | own_aliases
    for child in node["children"]:
        annotate_correlation(child, child_scope)


def max_correlated_depth(node):
    child_depths = [max_correlated_depth(c) for c in node["children"]]
    best_child = max(child_depths, default=0)
    return (1 + best_child) if node.get("correlated") else best_child


def analyze_sql(sql_text):
    cleaned = strip_sql_noise(sql_text)

    cross_join_count = len(CROSS_JOIN_RE.findall(cleaned))
    total_join_count = len(JOIN_RE.findall(cleaned))
    regular_join_count = total_join_count - cross_join_count

    root = build_tree(cleaned)
    annotate_correlation(root, set())
    correlated_depth = max_correlated_depth(root)
    subquery_time_exponent = 1 + correlated_depth

    joins_exponent = 2 if (cross_join_count > 0 or regular_join_count >= 3) else 1
    final_time_exponent = max(joins_exponent, subquery_time_exponent)

    has_group_by = bool(GROUP_BY_RE.search(cleaned))
    has_distinct = bool(DISTINCT_RE.search(cleaned))
    has_order_by = bool(ORDER_BY_RE.search(cleaned))
    has_window = bool(WINDOW_RE.search(cleaned))
    has_select_star = bool(SELECT_STAR_RE.search(cleaned)) and not LIMIT_RE.search(cleaned)

    if final_time_exponent == 1:
        time_complexity = "O(n log n)" if (has_group_by or has_distinct or has_order_by or has_window) else "O(n)"
    elif final_time_exponent == 2:
        time_complexity = "O(n^2)"
    else:
        time_complexity = f"O(n^{final_time_exponent})"

    if cross_join_count > 0:
        space_complexity = "O(n^2)"
    elif (regular_join_count >= 1 or has_group_by or has_distinct or has_order_by
          or has_window or correlated_depth >= 1):
        space_complexity = "O(n)"
    else:
        space_complexity = "O(1)"

    patterns = []
    if regular_join_count:
        patterns.append(f"{regular_join_count} join(s)")
    if cross_join_count:
        patterns.append("cross join")
    if correlated_depth >= 1:
        patterns.append(f"correlated subquery (nesting depth {correlated_depth})")
    if has_group_by:
        patterns.append("group by")
    if has_distinct:
        patterns.append("distinct")
    if has_order_by:
        patterns.append("order by")
    if has_window:
        patterns.append("window function")
    if has_select_star:
        patterns.append("select * (no limit)")

    flagged = final_time_exponent >= 2

    suggestions = []
    if cross_join_count:
        suggestions.append(
            "Add an explicit join predicate or restructure to avoid the cartesian "
            "product; if intentional, pre-aggregate one side first to shrink cardinality."
        )
    if regular_join_count >= 3:
        suggestions.append(
            "Confirm every join key is indexed, push filters down before joining, "
            "and consider materializing an intermediate model to cut join fan-out."
        )
    if correlated_depth == 1:
        suggestions.append(
            "Rewrite the correlated subquery as a window function "
            "(e.g. COUNT/ROW_NUMBER OVER PARTITION BY) or a pre-aggregated join so it "
            "runs once per group instead of once per row."
        )
    elif correlated_depth >= 2:
        suggestions.append(
            "Nested correlated subqueries compound cost per row; flatten into staged "
            "CTEs with window functions or aggregated joins, each materialized once."
        )
    if has_select_star:
        suggestions.append(
            "Project only the columns downstream consumers need instead of SELECT *."
        )

    return {
        "time_complexity": time_complexity,
        "space_complexity": space_complexity,
        "flagged_for_optimization": "Y" if flagged else "N",
        "detected_patterns": "; ".join(patterns) if patterns else "none",
        "suggested_optimization": " ".join(suggestions) if suggestions else "",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models-dir", default=str(Path(__file__).parent / "models"))
    parser.add_argument("--output", default=str(Path(__file__).parent / "complexity_report.csv"))
    parser.add_argument(
        "--strict", action="store_true",
        help="exit non-zero if any model is O(n^2) or worse (hard gate instead of warning)",
    )
    args = parser.parse_args()

    models_dir = Path(args.models_dir)
    sql_files = sorted(models_dir.glob("*.sql"))
    if not sql_files:
        print(f"No .sql files found in {models_dir}", file=sys.stderr)
        sys.exit(0)

    rows = []
    for path in sql_files:
        result = analyze_sql(path.read_text(encoding="utf-8"))
        rows.append({"file_name": path.name, **result})

    output_path = Path(args.output)
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "file_name", "time_complexity", "space_complexity",
            "flagged_for_optimization", "detected_patterns", "suggested_optimization",
        ])
        writer.writeheader()
        writer.writerows(rows)

    flagged_rows = [r for r in rows if r["flagged_for_optimization"] == "Y"]

    print(f"Wrote {len(rows)} model(s) to {output_path}")
    if flagged_rows:
        print(f"\n{len(flagged_rows)} model(s) flagged at O(n^2) or worse:")
        for r in flagged_rows:
            print(f"  ::warning file={r['file_name']}::"
                  f"{r['file_name']} is {r['time_complexity']} time / {r['space_complexity']} space "
                  f"({r['detected_patterns']})")
    else:
        print("\nNo models at O(n^2) or worse.")

    if args.strict and flagged_rows:
        sys.exit(1)


if __name__ == "__main__":
    main()
