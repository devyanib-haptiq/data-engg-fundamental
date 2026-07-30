# SQL Complexity Analyzer — Documentation

## 1. Business context

**Ticket:** time/space complexity monitoring and optimization for scheduled
SQL jobs.
**Goal:** reduce memory usage and reduce the time scheduled jobs take, by
catching algorithmically expensive SQL patterns (`O(n²)` and worse) before
they ship, and giving engineers a concrete starting point to fix them.

This POC delivers three things the ticket asked for:

1. An **agent** (`analyzer.py`) that scans every SQL file in `models/` and
   estimates its algorithmic complexity.
2. A **CSV summary** (`complexity_report.csv`) with `file_name`,
   `time_complexity`, `space_complexity` (plus a few extra columns that
   make the flag actionable).
3. A **CI/CD check** (`.github/workflows/sql-complexity-check.yml`) that
   surfaces every `O(n²)`-or-worse model as a build warning.

---

## 2. What it does, in one paragraph

`analyzer.py` reads each `.sql` file as plain text — it never connects to a
database and never sees real rows or real row counts. It looks for
structural red flags (chained joins, cross joins, correlated subqueries,
sorts/aggregations), and from those red flags derives a worst-case
Big-O label for time and space. Anything at `O(n²)` or worse is flagged,
given a plain-English reason, and given a suggested rewrite. The same logic
runs locally (`python analyzer.py`) and in CI (on every PR that touches a
model).

---

## 3. Why static text analysis, and not something else

Three ways to measure query cost exist, in increasing order of cost/effort:

| Approach | What it needs | What this POC uses |
|---|---|---|
| **Static text analysis** | Just the `.sql` file | ✅ this POC |
| **Query plan analysis** (`EXPLAIN`) | A live connection to the warehouse, real statistics | not built (see §8) |
| **Runtime profiling** | Actually running the job and measuring wall-clock/memory | not built (see §8) |

Static analysis was chosen for the POC because it:
- runs in CI with zero infrastructure (no warehouse credentials, no test
  data, no network access),
- is fast enough to run on every PR,
- catches the class of bug the ticket cares about (algorithmic shape, not
  a one-off slow day on the warehouse).

The trade-off, made explicit: it cannot tell you the *actual* runtime,
because it doesn't know table sizes, indexes, partitioning, or the
optimizer. It tells you "this pattern tends to blow up as data grows" —
which is exactly the class of problem the ticket is about (jobs getting
slower/heavier as data volume grows over time).

---

## 4. How it works internally

### 4.1 Pipeline

```
.sql file (text)
   │
   ▼
strip_sql_noise()          removes comments and string-literal contents
   │
   ▼
build_tree()                finds every parenthesized "(select ...)" block,
   │                        recursively, to locate subqueries and how
   │                        they nest inside each other
   ▼
annotate_correlation()      for each subquery, checks whether it references
   │                        a table alias defined by an *outer* query
   │                        (= correlated) or only its own aliases
   │                        (= independent)
   ▼
max_correlated_depth()      how many levels of correlated subquery are
   │                        nested inside each other (0, 1, 2, ...)
   ▼
regex scans                count JOINs, CROSS JOINs, GROUP BY, DISTINCT,
   │                        ORDER BY, window functions (OVER(...)),
   │                        SELECT * without LIMIT
   ▼
rule table (§5)             combine all signals into one time label and
   │                        one space label
   ▼
complexity_report.csv       file_name, time_complexity, space_complexity,
                            flagged_for_optimization, detected_patterns,
                            suggested_optimization
```

### 4.2 The interesting part: detecting correlated subqueries

A **correlated subquery** is a subquery that mentions a table from its
*parent* query. Because the database can't evaluate it once and reuse the
answer — it has to re-run it for every row the parent produces — it's the
single most expensive pattern this tool looks for.

Example (`models/correlated_subquery.sql`):

```sql
select
    o.order_id,
    (
        select count(*)
        from raw.orders o2
        where o2.customer_id = o.customer_id   -- <-- references outer "o"
    ) as prior_order_count
from raw.orders o
```

To detect this without a real SQL parser, the analyzer:

1. Finds the `(select ...)` block and its matching closing `)` by counting
   parentheses depth (`find_paren_subqueries`).
2. Builds a tree of subqueries-within-subqueries (`build_tree`).
3. For each node, extracts:
   - **its own aliases** — table aliases it defines itself (`o2` here), and
   - **its own references** — every `alias.column` it uses (`o2`, `o` here).
4. Walks the tree top-down, carrying forward the set of aliases defined by
   every ancestor query. If a node references an alias that belongs to an
   ancestor and *not* to itself, it's correlated.
5. Recurses: if a correlated subquery itself contains another correlated
   subquery, the nesting depth increases (this is how
   `models/nested_correlated_subquery.sql` gets flagged `O(n³)` instead of
   `O(n²)` — each level of correlation multiplies the cost again).

This is a heuristic, not a real SQL grammar parser — see §7 for where it
can be fooled.

---

## 5. The complexity rules

### Time complexity

| Signal | Exponent contribution |
|---|---|
| 0–2 regular joins, no correlation | 1 → `O(n)` |
| 3+ regular joins | 2 → `O(n²)` |
| `CROSS JOIN` present | 2 → `O(n²)` |
| correlated subquery, depth *d* | 1+*d* (depth 1 → `O(n²)`, depth 2 → `O(n³)`, ...) |
| the query also has `GROUP BY` / `DISTINCT` / `ORDER BY` / a window function, and nothing above pushed it past exponent 1 | `O(n log n)` instead of `O(n)` |

The final exponent is the **maximum** of the join signal and the
correlated-subquery signal (they're independent risks, not additive,
except correlation compounds with itself via nesting).

### Space complexity

| Signal | Label |
|---|---|
| `CROSS JOIN` present | `O(n²)` (materializes the full cartesian product) |
| any join, `GROUP BY`, `DISTINCT`, `ORDER BY`, window function, or correlated subquery | `O(n)` (needs a hash table or sort buffer) |
| none of the above (plain filtered scan) | `O(1)` |

### Extra signal (doesn't change the Big-O label, but is flagged)

- `SELECT *` with no `LIMIT` → noted as a memory/row-width concern in
  `detected_patterns` and `suggested_optimization`, because pulling every
  column of every row is a real memory cost even when the *algorithm* is
  linear.

### Worked examples

| File | Signals found | Time | Space |
|---|---|---|---|
| `simple_select.sql` | none | `O(n)` | `O(1)` |
| `single_join.sql` | 1 join | `O(n)` | `O(n)` |
| `multi_join_chain.sql` | 5 joins | `O(n²)` | `O(n)` |
| `cross_join_example.sql` | cross join | `O(n²)` | `O(n²)` |
| `correlated_subquery.sql` | correlated, depth 1 | `O(n²)` | `O(n)` |
| `nested_correlated_subquery.sql` | correlated, depth 2 | `O(n³)` | `O(n)` |
| `group_by_aggregation.sql` | group by, order by | `O(n log n)` | `O(n)` |
| `window_function.sql` | window function | `O(n log n)` | `O(n)` |
| `select_star_wide.sql` | select * (no limit) | `O(n)` | `O(1)` |

---

## 6. When to use this / when not to

**Use it when:**
- reviewing a new or changed SQL model before it merges, to catch an
  obviously expensive pattern early;
- doing a periodic sweep of an existing `models/` directory to prioritize
  which jobs are worth profiling for real;
- you want a cheap, infrastructure-free CI signal (no warehouse connection
  needed) that flags risk trends over time.

**Don't rely on it when:**
- you need an actual runtime/cost number — use `EXPLAIN`/query-plan
  analysis or real profiling against production-sized data instead;
- a query is already known-slow and you need root-cause diagnosis — this
  tool tells you *what pattern* to suspect, not *why* it's slow on your
  specific data distribution;
- the SQL uses heavy dialect-specific syntax the regexes don't expect (see
  §7) — verify flagged/unflagged results with a human read for anything
  business-critical.

---

## 7. Known limitations (be upfront about these)

- **No real parser.** Alias and reference detection is regex-based. Unusual
  formatting, quoted identifiers, or dialect-specific join syntax can
  confuse it.
- **No knowledge of scale.** It can't tell a 3-join query on three 100-row
  dimension tables (irrelevant) from the same shape on three
  billion-row fact tables (expensive). Every label is a worst-case
  structural signal, not a measured cost.
- **No index/partition awareness.** A join on a well-indexed key can be
  effectively `O(n log n)` in reality; the analyzer still counts it toward
  the join-count heuristic.
- **Cross joins are sometimes intentional and unavoidable** (e.g. building
  a date × region spine). The tool will keep flagging them — correctly, as
  a structural fact — but the fix in that case is bounding input size, not
  eliminating the join (see `optimized_examples/cross_join_example_optimized.sql`).

## 8. Natural next steps (not built in this POC)

- Feed real `EXPLAIN`/query-plan output for higher-confidence cost
  estimates on models the static check flags.
- Track the CSV output over time (e.g. commit it, or push to a dashboard)
  to see whether the number of flagged models is trending up or down.
- Turn the CI check into a hard gate (`--strict` flag already exists) once
  the team trusts the heuristic isn't noisy.
- Extend the rule table for other expensive patterns your warehouse
  specifically cares about (e.g. `NOT IN` with a subquery, implicit
  casts blocking index usage, missing partition filters).

---

## 9. How to run it

```bash
cd sql_complexity_poc

# Analyze models/, write complexity_report.csv
python analyzer.py

# Same, but exit 1 if anything is O(n^2) or worse (hard-gate mode)
python analyzer.py --strict

# Point it at a different folder (e.g. the optimized rewrites)
python analyzer.py --models-dir optimized_examples --output optimized_report.csv
```

CI runs the first form automatically on any PR/push touching
`sql_complexity_poc/models/**.sql`, publishes a markdown table to the job
summary, prints a `::warning::` annotation per flagged model, and uploads
the CSV as a build artifact — without failing the build.

---

## 10. File map

```
sql_complexity_poc/
├── analyzer.py                  the agent
├── models/                      sample SQL models (one per pattern)
├── optimized_examples/          rewrites of the 4 flagged models
├── complexity_report.csv        latest generated report
├── README.md                    quick-start version of this document
└── DOCUMENTATION.md             this file
```
