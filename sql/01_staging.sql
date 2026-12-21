-- Reference tables read straight from data/
CREATE OR REPLACE TABLE stg_sources AS
SELECT * FROM read_csv_auto('{data}/sources.csv');

CREATE OR REPLACE TABLE stg_wcs_2021 AS
SELECT * FROM read_csv_auto('{data}/ca_waste_characterization_2021.csv');

CREATE OR REPLACE TABLE stg_oregon_fees AS
SELECT * FROM read_csv_auto('{data}/oregon_fees_2025.csv');
