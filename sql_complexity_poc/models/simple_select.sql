-- Straight single-table scan with a filter. Baseline O(n) case.
select
    order_id,
    customer_id,
    order_date,
    order_total
from raw.orders
where order_date >= dateadd('day', -30, current_date)
