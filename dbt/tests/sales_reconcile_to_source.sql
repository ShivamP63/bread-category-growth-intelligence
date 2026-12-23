-- Rebuild total bread sales straight from the raw file and compare.
with source as (
    select sum(t.sales_value) as sales
    from read_parquet('{{ var("raw_path") }}/transactions.parquet') as t
    inner join read_parquet('{{ var("raw_path") }}/products.parquet') as p using (product_id)
    where p.product_category = 'BAKED BREAD/BUNS/ROLLS' and t.quantity > 0
        and p.product_type in (select product_type from {{ ref('segment_map') }})
),
modelled as (select sum(sales) as sales from {{ ref('fct_bread_sales') }})
select source.sales, modelled.sales from source, modelled
where abs(source.sales - modelled.sales) > 0.01
