-- Grain: one product in one basket.
select
    t.basket_id,
    t.product_id,
    t.household_id,
    t.store_id,
    t.week,
    t.sale_date,
    t.quantity as units,
    t.sales_value as sales,
    -- What the shopper would have paid with no loyalty or store coupon discount.
    t.sales_value + t.retail_disc + t.coupon_match_disc as list_sales,
    t.retail_disc + t.coupon_match_disc as store_discount
from {{ ref('stg_transactions') }} as t
inner join {{ ref('dim_product') }} as p using (product_id)
where t.quantity > 0 and t.sales_value > 0
