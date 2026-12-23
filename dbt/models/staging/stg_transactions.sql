select
    household_id,
    store_id,
    basket_id,
    product_id,
    cast(week as integer) as week,
    cast(transaction_timestamp as date) as sale_date,
    quantity,
    sales_value,
    retail_disc,
    coupon_disc,
    coupon_match_disc
from read_parquet('{{ var("raw_path") }}/transactions.parquet')
