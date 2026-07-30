-- Correlated subquery nested inside another correlated subquery.
-- Each outer row drives an inner scan that itself drives another inner
-- scan, so cost compounds multiplicatively. O(n^3).
select
    o.order_id,
    o.customer_id,
    (
        select count(*)
        from raw.orders o2
        where o2.customer_id = o.customer_id
          and (
              select count(*)
              from raw.order_items oi2
              where oi2.order_id = o2.order_id
          ) > 0
    ) as prior_orders_with_items
from raw.orders o
