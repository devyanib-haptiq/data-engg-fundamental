-- Optimized rewrite of models/cross_join_example.sql.
-- A date x region spine is inherently a cartesian product by definition,
-- so this stays a CROSS JOIN and the analyzer will (correctly) keep
-- flagging it -- the structural risk is real, not a false positive.
-- What we CAN do is shrink n and m before multiplying them: only spine
-- the incremental date window this run actually needs, and only the
-- regions that are currently active, instead of the full history of both.
-- Result: still O(n*m) / O(n^2) by class, but n and m are now bounded to
-- the minimum required rows instead of full table scans, which is what
-- actually drives down memory and runtime for this model.
select
    d.calendar_date,
    r.region_name
from raw.date_spine d
cross join raw.regions r
where d.calendar_date >= dateadd('day', -7, current_date)
  and r.is_active = true
