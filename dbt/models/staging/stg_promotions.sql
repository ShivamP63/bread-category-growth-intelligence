-- The source repeats some product-store-week keys with different placements.
-- Collapse them so a join to sales can never multiply rows.
select
    product_id,
    store_id,
    cast(week as integer) as week,
    bool_or(display_location <> '0') as on_display,
    bool_or(mailer_location <> '0') as in_mailer,
    count(*) as source_rows
from read_parquet('{{ var("raw_path") }}/promotions.parquet')
where product_id in (select product_id from {{ ref('dim_product') }})
group by all
