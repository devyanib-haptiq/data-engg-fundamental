-- Window function: requires a partition + sort pass, O(n log n) time,
-- O(n) space for the partition buffers.
select
    order_id,
    customer_id,
    order_date,
    order_total,
    row_number() over (
        partition by customer_id
        order by order_date desc
    ) as recency_rank
from raw.orders
