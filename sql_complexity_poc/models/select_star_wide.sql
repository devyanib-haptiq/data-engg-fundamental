-- SELECT * on a wide fact table with no filter or limit: not worse time
-- complexity, but pulls every column of every row into memory. Flags a
-- space concern independent of the join/subquery cost model.
select *
from raw.orders
