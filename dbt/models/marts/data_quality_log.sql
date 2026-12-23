-- Every known source issue, how many rows it touches and what was done about it.
select 'Sales with no matching product' as issue, count(*) as rows_affected,
    'Left out: brand and category are unknown' as treatment
from {{ ref('stg_transactions') }} anti join {{ ref('stg_products') }} using (product_id)
union all
select 'Bread rows with zero units or zero sales', count(*), 'Left out of sales and price metrics'
from {{ ref('stg_transactions') }} inner join {{ ref('dim_product') }} using (product_id)
where quantity <= 0 or sales_value <= 0
union all
select 'Bread promotion keys listed more than once', count(*), 'Merged into one row per product, store and week'
from {{ ref('stg_promotions') }} where source_rows > 1
union all
select 'Products filed under bread that are not bread', count(*), 'Left out through the segment map'
from {{ ref('stg_products') }}
where product_category = 'BAKED BREAD/BUNS/ROLLS'
    and product_type not in (select product_type from {{ ref('segment_map') }})
union all
select 'Bread sales in partial weeks 1 and 53', count(*), 'Kept in the fact table, left out of trends and headline metrics'
from {{ ref('fct_bread_sales') }} inner join {{ ref('dim_week') }} using (week) where not is_full_week
union all
select 'Stores with no promotion tracking', count(*), 'Left out of promotion analysis: no record is not the same as no promotion'
from {{ ref('dim_store') }} where not has_promo_tracking
