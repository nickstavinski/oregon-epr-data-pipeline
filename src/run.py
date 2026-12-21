import sys
import time

from build_dashboard import main as build_dashboard
from pipeline import ROOT, assert_checks, build

MARTS = [
    "mart_or_classes",
    "mart_or_scope",
    "mart_or_substream_cmp",
    "mart_or_plastic",
    "mart_or_vs_ca",
    "mart_or_fee_context",
    "mart_or_trend_classes",
    "mart_or_trend_scope",
    "mart_or_item_match",
]

UNFLAGGED_SQL = """
    SELECT material, SUM(corr_pct) AS corr_pct
    FROM or_silver
    WHERE row_type = 'leaf'
      AND substream = 'All substreams'
      AND rma_covered IS NULL
    GROUP BY 1
"""


def run():
    start = time.time()
    outputs = ROOT / "outputs"
    (outputs / "marts").mkdir(parents=True, exist_ok=True)
    (ROOT / "build").mkdir(exist_ok=True)

    # Build the database and stop if any check fails
    con = build(str(ROOT / "build" / "epr.duckdb"))
    checks = assert_checks(con)
    checks.to_csv(outputs / "qa_report.csv", index=False)

    # Write each mart as CSV
    for mart in MARTS:
        path = outputs / "marts" / f"{mart}.csv"
        con.execute(f"COPY {mart} TO '{path}' (HEADER)")

    unflagged = con.execute(UNFLAGGED_SQL).df()
    unflagged.to_csv(outputs / "unflagged_items.csv", index=False)

    page = build_dashboard(con=con)
    con.close()

    elapsed = time.time() - start
    print(
        f"{len(checks)} checks passed, "
        f"{len(unflagged)} unflagged item(s), "
        f"dashboard at {page.relative_to(ROOT)} ({elapsed:.1f}s)"
    )


if __name__ == "__main__":
    sys.exit(run())
