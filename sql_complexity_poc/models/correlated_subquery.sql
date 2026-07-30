-- Correlated subquery: the inner select re-executes once per outer row,
-- so the engine can't collapse this into a single hash/merge join. O(n^2).
select
    o.order_id,
    o.customer_id,
    o.order_total,
    (
        select count(*)
        from raw.orders o2
        where o2.customer_id = o.customer_id
          and o2.order_date < o.order_date
    ) as prior_order_count
from raw.orders o
