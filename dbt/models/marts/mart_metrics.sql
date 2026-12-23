-- The single source of truth for every headline number.
-- Power BI, Tableau, the Excel file and the memo are all checked against it.
with base as (
    select f.*, p.brand_type, p.segment, w.period
    from {{ ref('fct_bread_sales') }} as f
    inner join {{ ref('dim_product') }} as p using (product_id)
    inner join {{ ref('dim_week') }} as w using (week)
    where w.is_full_week
),
agg as (
    select
        coalesce(period, 'Full year') as period,
        coalesce(segment, 'All bread') as segment,
        coalesce(brand_type, 'Total') as brand_type,
        sum(sales) as sales,
        sum(units) as units,
        sum(list_sales) as list_sales,
        sum(store_discount) as store_discount,
        count(distinct household_id) as buying_households,
        count(distinct store_id) as selling_stores
    from base
    group by cube (period, segment, brand_type)
)
select
    a.*,
    a.sales / t.sales as dollar_share,
    a.units / t.units as unit_share,
    a.sales / a.units as avg_price,
    a.list_sales / a.units as avg_list_price,
    a.store_discount / a.list_sales as discount_rate,
    a.buying_households / (select count(*) from {{ ref('dim_household') }}) as penetration,
    a.sales / a.buying_households as sales_per_buyer
from agg as a
inner join agg as t
    on a.period = t.period and a.segment = t.segment and t.brand_type = 'Total'
