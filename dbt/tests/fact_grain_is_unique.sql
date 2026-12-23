select basket_id, product_id, count(*) as n
from {{ ref('fct_bread_sales') }} group by all having count(*) > 1
