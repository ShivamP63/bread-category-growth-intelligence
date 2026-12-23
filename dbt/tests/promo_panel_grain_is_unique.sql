select product_id, store_id, week, count(*) as n
from {{ ref('fct_promo_panel') }} group by all having count(*) > 1
