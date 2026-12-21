from pathlib import Path

import duckdb
import pandas as pd

from oregon import attach_flags, flags_clean, load_workbook_tidy

ROOT = Path(__file__).resolve().parents[1]

SQL_FILES = [
    "01_staging.sql",
    "02_silver.sql",
    "03_marts.sql",
    "04_validation.sql",
]


def load_bronze(data_dir):
    tidy_2023, flags = load_workbook_tidy(
        data_dir / "oregon" / "A01-Statewide-2023.xlsx", 2023
    )
    tidy_2016, _ = load_workbook_tidy(
        data_dir / "oregon" / "A01-StatewideWCS16.xlsx", 2016
    )

    tidy_2023 = attach_flags(tidy_2023, flags_clean(flags))
    return pd.concat([tidy_2023, tidy_2016], ignore_index=True)


def build(db=":memory:", data_dir=None):
    data_dir = Path(data_dir or ROOT / "data")
    con = duckdb.connect(db)

    try:
        con.execute("SET enable_progress_bar = false")
    except duckdb.Error:
        pass

    con.register("or_bronze", load_bronze(data_dir))

    for name in SQL_FILES:
        sql = (ROOT / "sql" / name).read_text()
        sql = sql.replace("{data}", str(data_dir))
        con.execute(sql)

    return con


def assert_checks(con):
    checks = con.execute("SELECT * FROM qa_checks").df()
    failed = checks[~checks["passed"]]

    if len(failed) > 0:
        raise AssertionError("failed checks:\n" + failed.to_string())
    return checks
