-- Optimized rewrite of models/multi_join_chain.sql.
-- The original chained 5 joins in a single model, fanning out the row
-- count at every step on each scheduled run. Here the order/customer/
-- product join is resolved once upstream in an incrementally materialized
-- staging model (marts.fct_orders_enriched), so this model only has to
-- join the remaining two tables at query time.
-- Result: 5 joins -> 2 joins in this file, O(n^2) -> O(n) time.
-- (The upstream model still performs those joins once, on an incremental
-- basis, instead of on every downstream query.)
select
    fo.order_id,
    fo.order_total,
    fo.customer_name,
    fo.product_name,
    fo.category,
    s.shipment_status,
    w.warehouse_name
from marts.fct_orders_enriched fo
join raw.shipments s
    on s.order_id = fo.order_id
join raw.warehouses w
    on w.warehouse_id = s.warehouse_id
