-- Aggregation requires a sort or hash-group pass: O(n log n) time,
-- O(n) space to hold group buckets.
select
    customer_id,
    date_trunc('month', order_date) as order_month,
    count(*) as order_count,
    sum(order_total) as total_spend
from raw.orders
group by 1, 2
order by 1, 2
