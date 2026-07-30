-- CROSS JOIN with no join predicate: cartesian product, always O(n*m).
select
    d.calendar_date,
    r.region_name
from raw.date_spine d
cross join raw.regions r
