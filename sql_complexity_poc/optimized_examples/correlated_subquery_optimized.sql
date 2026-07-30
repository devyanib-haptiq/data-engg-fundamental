-- Optimized rewrite of models/correlated_subquery.sql.
-- Replaces the per-row correlated subquery with a single windowed pass:
-- the engine computes the running count once per customer partition
-- instead of re-scanning raw.orders for every outer row.
-- Result: O(n^2) -> O(n log n) time, no change to O(n) space.
select
    order_id,
    customer_id,
    order_total,
    count(*) over (
        partition by customer_id
        order by order_date
        rows between unbounded preceding and 1 preceding
    ) as prior_order_count
from raw.orders
