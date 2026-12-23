select
    product_id,
    manufacturer_id,
    department,
    brand,
    product_category,
    product_type,
    nullif(package_size, 'NA') as package_size
from read_parquet('{{ var("raw_path") }}/products.parquet')
