select household_id, age, income, household_size, kids_count
from read_parquet('{{ var("raw_path") }}/demographics.parquet')
