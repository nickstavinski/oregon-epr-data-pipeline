import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import oregon

XLSX_2023 = ROOT / "data" / "oregon" / "A01-Statewide-2023.xlsx"
XLSX_2016 = ROOT / "data" / "oregon" / "A01-StatewideWCS16.xlsx"


SCOPE_ROWS = [
    ("Total covered under RMA", "rma_covered", "RMA"),
    ("Total not covered under RMA", "rma_covered", "Not RMA"),
    ("Total packaging", "category", "Packaging"),
    ("Total products", "category", "Product"),
]


@pytest.fixture(scope="module")
def tidy_2023():
    tidy, flags = oregon.load_workbook_tidy(XLSX_2023)
    return tidy, oregon.flags_clean(flags)


@pytest.fixture(scope="module")
def tidy_2016():
    tidy, flags = oregon.load_workbook_tidy(XLSX_2016, 2016)
    assert flags is None
    return tidy


def descendant_leaf_sum(sheet, group_row, col):
    """Sum of col over every item nested anywhere under group_row."""
    total = 0.0

    for k in range(group_row + 1, len(sheet)):
        if sheet["row_type"].iloc[k] != "leaf":
            continue

        # Walk up the parents until reaching group_row or the top
        current = k
        while True:
            parent = sheet["parent"].iloc[current]
            if parent is None or (isinstance(parent, float)
                                  and np.isnan(parent)):
                break

            is_parent = (sheet["material"] == parent) & (sheet.index < current)
            current = sheet.index[is_parent].max()
            if current == group_row:
                total += sheet[col].iloc[k]
                break

    return total


# ---- 2023 workbook ----

def test_shape(tidy_2023):
    tidy, _ = tidy_2023
    assert tidy["sheet"].nunique() == 10
    assert (tidy.groupby("sheet").size() == 251).all()


def test_leaves_sum_to_one(tidy_2023):
    tidy, _ = tidy_2023
    leaves = tidy[tidy["row_type"] == "leaf"]
    sums = leaves.groupby("sheet")[["field_pct", "corr_pct"]].sum()
    assert np.allclose(sums.values, 1.0, atol=1e-6)


@pytest.mark.parametrize("col", ["field_pct", "corr_pct", "clean_tons"])
def test_groups_equal_sum_of_leaves(tidy_2023, col):
    tidy, _ = tidy_2023
    sheet = tidy[tidy["sheet"] == "S23TOT"].reset_index(drop=True)
    abs_tol = 0.5 if col == "clean_tons" else 1e-6

    for i in sheet.index[sheet["row_type"] == "group"]:
        expected = sheet[col].iloc[i]
        actual = descendant_leaf_sum(sheet, i, col)
        group_name = sheet["material"].iloc[i]
        assert actual == pytest.approx(expected, rel=1e-6, abs=abs_tol), (
            group_name
        )


def test_collection_substreams_add_to_total(tidy_2023):
    tidy, _ = tidy_2023
    tons = (
        tidy.groupby(["sheet", "substream_kind"])["substream_total_tons"]
        .first()
        .reset_index()
    )

    def kind_tons(kind):
        return tons.loc[tons["substream_kind"] == kind,
                        "substream_total_tons"]

    total = kind_tons("total").iloc[0]
    assert kind_tons("collection").sum() == pytest.approx(total, rel=1e-3)
    assert kind_tons("season").sum() == pytest.approx(total, rel=1e-3)


def test_intervals_bracket_estimates(tidy_2023):
    tidy, _ = tidy_2023
    rows = tidy.dropna(subset=["corr_lo", "corr_hi"])
    rows = rows[rows["corr_pct"] > 0.0005]

    inside = (
        (rows["corr_pct"] >= rows["corr_lo"] - 5e-4)
        & (rows["corr_pct"] <= rows["corr_hi"] + 5e-4)
    )
    assert inside.mean() > 0.97


def test_flag_coverage(tidy_2023):
    tidy, flags = tidy_2023
    is_item = (tidy["sheet"] == "S23TOT") & (tidy["row_type"] == "leaf")
    items = tidy[is_item]
    assert items["material"].isin(flags["material"]).mean() > 0.9


def test_flags_reproduce_published_totals(tidy_2023):
    tidy, flags = tidy_2023
    flagged = oregon.attach_flags(tidy, flags)

    for sheet_code in ["S23TOT", "S23RES", "S23COM"]:
        sheet = flagged[flagged["sheet"] == sheet_code]
        items = sheet[sheet["row_type"] == "leaf"]

        for label, flag_col, flag_value in SCOPE_ROWS:
            expected = sheet.loc[sheet["material"] == label, "corr_pct"]
            actual = items.loc[items[flag_col] == flag_value, "corr_pct"]
            expected = expected.iloc[0]
            assert actual.sum() == pytest.approx(expected, abs=2e-4), (
                sheet_code, label
            )


# ---- 2016 workbook: same parser, a different layout and four font

def test_2016_shape(tidy_2016):
    assert tidy_2016["sheet"].nunique() == 11
    assert (tidy_2016["year"] == 2016).all()


def test_2016_leaves_sum_to_one(tidy_2016):
    leaves = tidy_2016[tidy_2016["row_type"] == "leaf"]
    sums = leaves.groupby("sheet")[["field_pct", "corr_pct"]].sum()
    assert np.allclose(sums["corr_pct"], 1.0, atol=1e-6)

    # 2016 field results fall short of 1 by up to 0.005 pt in workbook
    assert np.allclose(sums["field_pct"], 1.0, atol=1e-4)


@pytest.mark.parametrize("col", ["field_pct", "corr_pct"])
def test_2016_groups_equal_sum_of_leaves(tidy_2016, col):
    sheet = tidy_2016[tidy_2016["sheet"] == "F16TOT"]
    sheet = sheet.reset_index(drop=True)

    for i in sheet.index[sheet["row_type"] == "group"]:
        expected = sheet[col].iloc[i]
        actual = descendant_leaf_sum(sheet, i, col)
        group_name = sheet["material"].iloc[i]
        assert actual == pytest.approx(expected, rel=1e-6, abs=1e-6), (
            group_name
        )
