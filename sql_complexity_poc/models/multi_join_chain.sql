-- Long chain of joins across several large fact/dim tables. Each additional
-- join fans out the intermediate row count, so the heuristic flags 3+ joins
-- as quadratic-or-worse until proven otherwise (indexes, selective filters).
select
    o.order_id,
    o.order_total,
    c.customer_name,
    p.product_name,
    p.category,
    s.shipment_status,
    w.warehouse_name
from raw.orders o
join raw.customers c
    on o.customer_id = c.customer_id
join raw.order_items oi
    on oi.order_id = o.order_id
join raw.products p
    on p.product_id = oi.product_id
join raw.shipments s
    on s.order_id = o.order_id
join raw.warehouses w
    on w.warehouse_id = s.warehouse_id
