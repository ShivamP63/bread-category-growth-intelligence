select
    week,
    min(sale_date) as week_start,
    week between {{ var('first_full_week') }} and {{ var('last_full_week') }} as is_full_week,
    'Q' || least(4, 1 + (greatest(week, 2) - 2) // 13) as period
from {{ ref('stg_transactions') }}
group by week
