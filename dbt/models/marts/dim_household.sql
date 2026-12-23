select
    h.household_id,
    coalesce(d.age, 'Unknown') as age,
    coalesce(d.income, 'Unknown') as income,
    coalesce(d.household_size, 'Unknown') as household_size,
    coalesce(d.kids_count, 'Unknown') as kids_count
from (select distinct household_id from {{ ref('stg_transactions') }}) as h
left join {{ ref('stg_demographics') }} as d using (household_id)
