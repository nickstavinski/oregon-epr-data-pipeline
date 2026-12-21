import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pipeline


def test_all_checks_pass():
    con = pipeline.build()
    checks = pipeline.assert_checks(con)
    assert len(checks) == 13


def test_fee_context_has_no_cost_column():
    # Fees are context only: disposed tons are never priced
    con = pipeline.build()
    columns = [
        row[0]
        for row in con.execute("DESCRIBE mart_or_fee_context").fetchall()
    ]
    assert not any("cost" in col or "usd" in col for col in columns)
