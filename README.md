# Quantifying Recycling Law Coverage: Oregon

Oregon's extended producer responsibility (EPR) packaging law makes producers responsible for the packaging material they sell. This portfolio project turns the state's 2016 and 2023 waste studies into verified tabulated data and an outcome dashboard. The goal of this work is to report the waste classes and quantities that Oregon's EPR law covered and how it has changed over time.

- Dashboard: [`dashboard/index.html`](dashboard/index.html) (opens in a browser, no code needed)
- Tableau: [Tableau Public](https://public.tableau.com/app/profile/nicholas.stavinski/vizzes)
- Data Pipeline: [`notebooks/oregon-epr-data-pipeline.ipynb`](notebooks/oregon-epr-data-pipeline.ipynb)

## Results

**2023**

- Oregon disposed of 3.59 million tons of waste. Plastic was 10.7 % and paper 11.2 % (corrected for contamination).
- **15.8 %** of disposed tons (566,000; 90 % interval 514,000 to 612,000) are materials covered by the packaging law.
- Coverage depends on how waste is collected: 28.9 % in compacting drop boxes, 5.0 % in self-haul loads.

**2016 to 2023**

- Disposal rose from 3.06 million tons to 3.59 million tons.
- Plastic's share rose from 8.9 % to 10.7% (271,000 to 383,000 tons), and glass fell from 2.3 % to 1.5 %. For both, the 90 % intervals don't overlap.
- Packaging rose from 14.0 % to 16.0 %.

**Oregon vs. California:** plastic is 13.0 % of Oregon's field samples (2023) and 13.7 % of California's (2021).

![Covered share by collection route](outputs/figures/or_rma_by_substream.png)

![2016 vs 2023](outputs/figures/or_2016_vs_2023.png)

## Operation

The state's Excel workbooks show their category structure only through fonts and indentation. One parser reads both years, then SQL (DuckDB) builds the tables in stages:

```
Excel workbooks -> parsed rows -> cleaned tables -> summary tables -> dashboard
```

**13 automated checks** run on every build, and the build stops if any fails. For example, items add up to 100 % in every sheet, collection routes add up to the statewide total, and items covered by the law reproduce the state's published total. Four mis-formatted rows in the 2016 workbook are corrected in code; the checks fail without the fix.

## Run

```bash
pip install -r requirements.txt
make run        # build, checks, tables, dashboard
make test
make notebook   # opens the data pipeline, walkthrough included herein
```

Tables are saved to `outputs/marts/` and figures to `outputs/figures/`. Data sources are listed in `data/sources.csv`.

## Limits

- These are disposed tons, not the amount of packaging sold. Oregon's fees apply to packaging sold, so fees are shown alongside disposal as context, never multiplied by it.
- Oregon and California define categories differently and sampled in different years, so only field results are compared.
- 2016 has no coverage flags, so the covered share is 2023 only. Category definitions also changed between studies, so only the packaging share is compared across years.
- Non-overlapping intervals are a strong signal, not a formal statistical test.

## Background

Related to my research on plastics recycling:

- Stavinski, N.; Maheshkar, V.; Thomas, S.; Dantu, K.; Velarde, L. Mid-Infrared Spectroscopy and Machine Learning for Postconsumer Plastics Recycling. *Environ. Sci.: Adv.* **2023**, *2* (8), 1099–1109. DOI: [10.1039/d3va00111c](https://doi.org/10.1039/d3va00111c)
