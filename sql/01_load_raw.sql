-- 01: Load the raw files. Everything stays text so drug codes keep their leading zeros.

CREATE OR REPLACE TABLE raw_package AS
SELECT * FROM read_csv('{raw}/package.csv', header = true, all_varchar = true, delim = ',', quote = '"');

CREATE OR REPLACE TABLE raw_product AS
SELECT * FROM read_csv('{raw}/product.csv', header = true, all_varchar = true, delim = ',', quote = '"');

CREATE OR REPLACE TABLE raw_medicaid AS
SELECT * FROM read_csv(['{raw}/sdud_2022.csv', '{raw}/sdud_2023.csv'],
                       header = true, all_varchar = true, delim = ',', quote = '"');

CREATE OR REPLACE TABLE raw_first_generics AS
SELECT * FROM read_csv('{reference}/first_generics_2022.csv', header = true, all_varchar = true, delim = ',', quote = '"');
