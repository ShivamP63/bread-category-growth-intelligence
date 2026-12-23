select
    p.product_id,
    p.manufacturer_id,
    p.brand as brand_type,
    m.segment,
    p.product_type,
    p.package_size
from {{ ref('stg_products') }} as p
inner join {{ ref('segment_map') }} as m using (product_type)
where p.product_category = 'BAKED BREAD/BUNS/ROLLS'
