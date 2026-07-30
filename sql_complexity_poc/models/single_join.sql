-- One equi-join on indexed keys: planner can hash/merge join, O(n) overall.
select
    o.order_id,
    o.order_total,
    c.customer_name,
    c.region
from raw.orders o
join raw.customers c
    on o.customer_id = c.customer_id
where o.order_date >= dateadd('day', -30, current_date)
