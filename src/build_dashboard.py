import base64
import json
from pathlib import Path

from pipeline import ROOT, assert_checks, build

# Workbook class name- display name
NAMES = {
    "TOTAL PLASTIC": "Plastic",
    "TOTAL PAPER": "Paper",
    "OTHER ORGANICS (containing carbon)": "Other organics",
    "OTHER INORGANICS": "Other inorganics",
    "ELECTRONICS, SMALL APPLIANCES": "Electronics, small appliances",
    "TOTAL MEDICAL WASTE": "Medical waste",
    "HAZARDOUS MATERIALS": "Hazardous materials",
    "GLASS": "Glass",
    "METAL": "Metal",
    "Water and Residue (Contamination)": "Water and residue",
}

VALUE_COLS = (
    "field_pct f, field_lo fl, field_hi fh, "
    "corr_pct c, corr_lo cl, corr_hi ch, clean_tons tons"
)

# One query per dashboard dataset
QUERIES = {
    "classes": f"""
        SELECT substream s, material_class m, {VALUE_COLS}
        FROM mart_or_classes
    """,
    "scope": f"""
        SELECT substream s, substream_kind k, scope,
               substream_total_tons n, {VALUE_COLS}
        FROM mart_or_scope
    """,
    "plastic": f"""
        SELECT material m, parent p, COALESCE(rma_covered, '') rma,
               {VALUE_COLS}
        FROM mart_or_plastic
        WHERE row_type = 'leaf'
        ORDER BY corr_pct DESC
    """,
    "vs_ca": """
        SELECT material_class m, or_share o, or_lo ol, or_hi oh,
               ca_share ca
        FROM mart_or_vs_ca
        ORDER BY or_share DESC
    """,
    "fees": """
        SELECT material_class m, disposed_packaging_tons t,
               fee_min lo, fee_max hi
        FROM mart_or_fee_context
        ORDER BY t DESC
    """,
    "trend": """
        SELECT material_class m,
               pct_2016 a, lo_2016 al, hi_2016 ah, tons_2016 "at",
               pct_2023 b, lo_2023 bl, hi_2023 bh, tons_2023 bt,
               intervals_overlap ov
        FROM mart_or_trend_classes
        ORDER BY pct_2023 DESC
    """,
    "trend_scope": """
        SELECT year y, substream_total_tons n, corr_pct c,
               corr_lo cl, corr_hi ch, clean_tons t
        FROM mart_or_trend_scope
        ORDER BY year
    """,
}


def font_faces():
    font_dir = ROOT / "assets" / "fonts"
    rules = []

    for weight, name in [(400, "Regular"), (600, "Bold")]:
        font_file = font_dir / f"IBMPlexSans-{name}-latin.woff2"
        font_bytes = font_file.read_bytes()
        encoded = base64.b64encode(font_bytes).decode()
        rules.append(
            '@font-face{font-family:"IBM Plex Sans";'
            f"font-weight:{weight};font-display:swap;"
            f'src:url(data:font/woff2;base64,{encoded}) format("woff2")}}'
        )

    return "\n".join(rules)


def query_records(con, sql):
    table = con.execute(sql).df()
    return json.loads(table.to_json(orient="records"))


def main(out=None, con=None):
    if con is None:
        con = build()
        assert_checks(con)

    data = {name: query_records(con, sql) for name, sql in QUERIES.items()}
    data["names"] = NAMES

    # Fill the template's two placeholders
    html = (ROOT / "dashboard" / "template.html").read_text()
    html = html.replace("/*FONTS*/", font_faces())
    html = html.replace("/*DATA*/", json.dumps(data, separators=(",", ":")))

    path = Path(out or ROOT / "dashboard" / "index.html")
    path.write_text(html)
    return path


if __name__ == "__main__":
    print(main())
