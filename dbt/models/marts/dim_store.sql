select
    store_id,
    store_id in (
        select distinct store_id
        from read_parquet('{{ var("raw_path") }}/promotions.parquet')
    ) as has_promo_tracking
from (select distinct store_id from {{ ref('stg_transactions') }})
