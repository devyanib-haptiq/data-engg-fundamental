# SQL Complexity Analyzer (POC)

**Business reason:** monitor and reduce the time/memory footprint of scheduled
SQL jobs by catching algorithmically expensive query patterns before they
reach production.

## What it does

`analyzer.py` statically scans every `.sql` file in `models/` and estimates
a **time** and **space** complexity label from structural signals — it does
not execute the query or read a query plan. Signals it looks for:

| Pattern | Effect |
|---|---|
| 3+ chained `JOIN`s | row count fans out at each step → `O(n^2)` |
| `CROSS JOIN` | cartesian product → `O(n^2)` time and space |
| correlated subquery | inner query re-runs per outer row → `O(n^2)`; each further level of nesting adds another exponent (`O(n^3)`, ...) |
| `GROUP BY` / `DISTINCT` / `ORDER BY` / window function | requires a sort or hash pass → `O(n log n)` time, `O(n)` space |
| `SELECT *` with no `LIMIT` | not a complexity-class issue, but flagged as a memory/row-width concern |

Output is `complexity_report.csv`:

```
file_name, time_complexity, space_complexity, flagged_for_optimization, detected_patterns, suggested_optimization
```

Any model at `O(n^2)` or worse gets `flagged_for_optimization = Y` and a
concrete rewrite suggestion.

## Honest limitations

This is a heuristic static-analysis POC, not a query-plan profiler:

- It doesn't know table sizes, indexes, partitioning, or the target engine's
  optimizer — a 3-way join on tiny, well-indexed dimension tables is not
  actually `O(n^2)` in practice. Treat flags as "worth a human look and a
  real `EXPLAIN`", not a proven runtime.
- Alias/correlation detection is regex-based, not a real SQL parser. It
  handles the common cases (including nested correlated subqueries) but can
  be fooled by unusual formatting or dialect-specific syntax.
- Some flagged patterns are structurally unavoidable (e.g. a date × region
  spine is a genuine cartesian product). The optimization there is bounding
  the input sizes, not eliminating the pattern — see
  `optimized_examples/cross_join_example_optimized.sql`.

## Usage

```bash
cd sql_complexity_poc
python analyzer.py                     # scans models/, writes complexity_report.csv
python analyzer.py --strict            # same, but exits 1 if anything is O(n^2)+
python analyzer.py --models-dir optimized_examples --output optimized_report.csv
```

## Layout

- `models/` — sample SQL models covering each detected pattern.
- `optimized_examples/` — rewrites of the 4 flagged models showing how each
  one was brought back to `O(n)` / `O(n log n)` (or, for the cross join,
  why it can't leave `O(n^2)` and what to do instead).
- `analyzer.py` — the analyzer/agent.
- `complexity_report.csv` — latest generated report (regenerate with the
  command above; also produced fresh by CI on every run).

## CI/CD integration

`.github/workflows/sql-complexity-check.yml` runs the analyzer on every PR
and push to `main` that touches `sql_complexity_poc/models/**.sql`. It:

1. Runs the analyzer and writes `complexity_report.csv`.
2. Publishes a markdown table of every model's complexity to the job
   summary, and emits a `::warning::` annotation for each `O(n^2)+` model.
3. Uploads the CSV as a build artifact.

This is **warning-only** — it never fails the build. To turn it into a hard
gate later, add `--strict` to the analyzer step in the workflow.
