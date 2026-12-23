-- Grain: product, store, full week. Zero-sales weeks are kept: without them,
-- promotions would look better than they are.
with pairs as (
    select f.product_id, f.store_id
    from {{ ref('fct_bread_sales') }} as f
    inner join {{ ref('dim_store') }} as s using (store_id)
    where s.has_promo_tracking
    group by all
    having count(distinct f.week) >= 4
),
sales as (
    select product_id, store_id, week, sum(units) as units, sum(sales) as sales
    from {{ ref('fct_bread_sales') }}
    group by all
)
select
    p.product_id,
    p.store_id,
    w.week,
    w.period,
    d.brand_type,
    d.segment,
    coalesce(s.units, 0) as units,
    coalesce(s.sales, 0) as sales,
    case
        when m.on_display and m.in_mailer then 'Flyer and display'
        when m.in_mailer then 'Flyer only'
        when m.on_display then 'Display only'
        else 'No promotion'
    end as promo_type
from pairs as p
cross join (select * from {{ ref('dim_week') }} where is_full_week) as w
inner join {{ ref('dim_product') }} as d using (product_id)
left join sales as s using (product_id, store_id, week)
left join {{ ref('stg_promotions') }} as m using (product_id, store_id, week)
