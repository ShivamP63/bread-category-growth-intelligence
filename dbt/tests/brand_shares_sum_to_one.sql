select period, segment, sum(dollar_share) as total
from {{ ref('mart_metrics') }} where brand_type <> 'Total'
group by all having abs(sum(dollar_share) - 1) > 0.000001
