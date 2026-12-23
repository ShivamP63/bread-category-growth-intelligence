select * from {{ ref('fct_bread_sales') }}
where sales / units not between 0.05 and 20 or list_sales + 0.001 < sales
