-- Optimized rewrite of models/nested_correlated_subquery.sql.
-- Flattens both correlated subqueries into a pre-aggregated CTE (computed
-- once, O(n)) plus a single left join and a window function, instead of
-- re-executing a nested scan for every order.
-- Result: O(n^3) -> O(n log n) time, O(n) space.
with order_item_counts as (
    select
        order_id,
        count(*) as item_count
    from raw.order_items
    group by order_id
),

orders_with_item_flag as (
    select
        o.order_id,
        o.customer_id,
        o.order_date,
        coalesce(oic.item_count, 0) > 0 as has_items
    from raw.orders o
    left join order_item_counts oic
        on oic.order_id = o.order_id
)

select
    order_id,
    customer_id,
    sum(case when has_items then 1 else 0 end) over (
        partition by customer_id
        order by order_date
        rows between unbounded preceding and 1 preceding
    ) as prior_orders_with_items
from orders_with_item_flag
