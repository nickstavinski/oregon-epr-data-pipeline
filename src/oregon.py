import re

import numpy as np
import openpyxl
import pandas as pd

# Sheet code (substream name, substream kind)
SHEETS_2023 = {
    "S23TOT": ("All substreams", "total"),
    "S23RES": ("Residential routes", "collection"),
    "S23COM": ("Commercial routes", "collection"),
    "S23MIX": ("Mixed routes", "collection"),
    "S23ROC": ("Compacting drop boxes", "collection"),
    "S23ROD": ("Loose drop boxes", "collection"),
    "S23SelfHaul": ("Self-haul", "collection"),
    "S23MRF": ("Dirty MRF residual", "collection"),
    "S23Cold": ("Cold season / Oct-Mar", "season"),
    "S23Warm": ("Warm season / Apr-Sep", "season"),
}

# Same layout as 2023 except the total-tons cell and the first data row
SHEETS_2016 = {
    "F16TOT": ("All substreams", "total"),
    "F16TOTRES": ("Residential routes", "collection"),
    "F16TOTCOM": ("Commercial routes", "collection"),
    "F16TOTMIX": ("Mixed routes", "collection"),
    "F16TOTROC": ("Compacting drop boxes", "collection"),
    "F16TOTROD": ("Loose drop boxes", "collection"),
    "F16TOTSHR": ("Self-haul", "collection"),
    "F16TOTMRF": ("Dirty MRF residual", "collection"),
    "F16TOTSPS": ("Special purpose landfill", "collection"),
    "F16TOTC": ("Cold season / Oct-Mar", "season"),
    "F16TOTW": ("Warm season / Apr-Sep", "season"),
}

# Rows whose font does not match their role in the 2016 workbook
# (checked by the leaf-sum test): two rock/dirt subtotals are in plain
# type, and two items are in italics.
FIX_2016 = {
    "Rock, dirt, litter": "group",
    "Rock, brick, dirt": "group",
    "Furniture (mixed material)": "leaf",
    "Water and Residue (Contamination)": "leaf",
}

LAYOUT = {
    2023: {"sheets": SHEETS_2023, "total_cell": "H2", "first_row": 4,
           "fix": {}},
    2016: {"sheets": SHEETS_2016, "total_cell": "F1", "first_row": 3,
           "fix": FIX_2016},
}

# Interval text in the workbook, e.g. "(1.2 - 3.4%)" and "(1,200 - 3,400)"
PCT_INTERVAL = re.compile(r"\(\s*([\d.]+)\s*-\s*([\d.]+)\s*%\s*\)")
TONS_INTERVAL = re.compile(r"\(\s*([\d,]+)\s*-\s*([\d,]+)\s*\)")
# Samples where the item was present, e.g. "12 / 40"
PRESENCE = re.compile(r"\s*(\d+)\s*/\s*(\d+)")

# Flag columns copied from the Supercategories sheet
FLAG_COLUMNS = {
    "Material": "material",
    "Covered under RMA": "rma_covered",
    "Packaging / Product / Non-manufactured": "category",
    "Carbon-containing": "carbon",
    "Compostable": "compostable",
    "Yard debris + unpackaged Food": "yard_food",
    "Curbside recyclables (legacy)": "curbside_legacy",
    "USCL": "uscl",
    "USCL + PRO+local Gov Lists excluding Yard debris": "uscl_pro",
    "Recovery Opportunities Exist": "recovery_exists",
}

# Names that differ between the data sheets and the Supercategories sheet
ALIASES = {
    "not curb-ok plastic tubs, pails 8 oz to 2 gal":
        "not curb-ok plastic tubs, pails 8 oz to 5 gal",
}


def parse_pct_interval(text):
    match = PCT_INTERVAL.search(text) if isinstance(text, str) else None
    if match is None:
        return np.nan, np.nan

    low = float(match.group(1)) / 100
    high = float(match.group(2)) / 100
    return low, high


def parse_tons_interval(text):
    match = TONS_INTERVAL.search(text) if isinstance(text, str) else None
    if match is None:
        return np.nan, np.nan

    low = float(match.group(1).replace(",", ""))
    high = float(match.group(2).replace(",", ""))
    return low, high


def row_type_from_font(cell):
    if cell.font.i:
        return "recombination"
    if cell.font.b:
        return "group"
    return "leaf"


def read_sheet(sheet, total_cell="H2", first_row=4, fix=None):
    fix = fix or {}
    total_tons = sheet[total_cell].value
    rows = []

    for row_num in range(first_row, sheet.max_row + 1):
        name_cell = sheet.cell(row_num, 1)
        if name_cell.value is None:
            continue

        raw_name = str(name_cell.value)
        material = raw_name.strip()
        indent = len(raw_name) - len(raw_name.lstrip(" "))
        row_type = fix.get(material) or row_type_from_font(name_cell)

        field_lo, field_hi = parse_pct_interval(sheet.cell(row_num, 3).value)
        corr_lo, corr_hi = parse_pct_interval(sheet.cell(row_num, 5).value)
        tons_lo, tons_hi = parse_tons_interval(sheet.cell(row_num, 7).value)

        presence_text = str(sheet.cell(row_num, 8).value or "")
        presence = PRESENCE.match(presence_text)
        n_present = int(presence.group(1)) if presence else np.nan
        n_samples = int(presence.group(2)) if presence else np.nan

        rows.append({
            "row_num": row_num,
            "material": material,
            "indent": indent,
            "row_type": row_type,
            "field_pct": sheet.cell(row_num, 2).value,
            "field_lo": field_lo,
            "field_hi": field_hi,
            "corr_pct": sheet.cell(row_num, 4).value,
            "corr_lo": corr_lo,
            "corr_hi": corr_hi,
            "clean_tons": sheet.cell(row_num, 6).value,
            "tons_lo": tons_lo,
            "tons_hi": tons_hi,
            "n_present": n_present,
            "n_samples": n_samples,
            "substream_total_tons": total_tons,
        })

    return pd.DataFrame(rows)


def find_group_spans(values, indents, row_types, tol=1e-9):
    n_rows = len(values)
    span_end = {}

    for i in range(n_rows):
        if row_types[i] != "group":
            continue

        end = None

        # A zero-valued group: take every deeper-indented row below it
        if values[i] == 0:
            j = i + 1
            while (j < n_rows and indents[j] > indents[i]
                   and row_types[j] != "recombination"):
                end = j
                j += 1
            span_end[i] = end
            continue

        # Otherwise add items until they reach the group's value
        running_sum = 0.0
        for j in range(i + 1, n_rows):
            if row_types[j] != "leaf":
                continue

            running_sum += values[j]
            if abs(running_sum - values[i]) <= tol + 1e-7 * abs(values[i]):
                end = j

                # Include trailing zero-valued items that are still nested
                k = j + 1
                while (k < n_rows and row_types[k] == "leaf"
                       and values[k] == 0 and indents[k] > indents[i]):
                    end = k
                    k += 1
                break

        span_end[i] = end

    return span_end


def assign_parents(sheet_rows):
    values = sheet_rows["corr_pct"].fillna(0).values
    indents = sheet_rows["indent"].values
    row_types = sheet_rows["row_type"].values
    span_end = find_group_spans(values, indents, row_types)

    parents = [None] * len(sheet_rows)
    for k in range(len(sheet_rows)):
        if row_types[k] == "recombination":
            continue

        for group_row, end in span_end.items():
            if end is not None and group_row < k <= end:
                parents[k] = group_row  

    return parents


def find_top_classes(sheet_rows, parent_rows):
    top_classes = []

    for k in range(len(sheet_rows)):
        if sheet_rows["row_type"].iloc[k] == "recombination":
            top_classes.append(None)
            continue

        current = k
        while parent_rows[current] is not None:
            current = parent_rows[current]
        top_classes.append(sheet_rows["material"].iloc[current])

    return top_classes


def read_flags(workbook):
    sheet = workbook["Supercategories"]
    rows = list(sheet.iter_rows(min_row=2, values_only=True))

    header = [
        str(name).strip() if name else f"col{i}"
        for i, name in enumerate(rows[0])
    ]
    flags = pd.DataFrame(rows[1:], columns=header)
    flags = flags.dropna(subset=["Material"])
    flags["Material"] = flags["Material"].astype(str).str.strip()

    # Drop the unnamed columns
    flags = flags.loc[:, ~flags.columns.str.startswith("col")]
    return flags


def load_workbook_tidy(path, year=2023):
    layout = LAYOUT[year]
    workbook = openpyxl.load_workbook(path, data_only=True)
    frames = []

    for code, (substream, kind) in layout["sheets"].items():
        sheet_rows = read_sheet(
            workbook[code],
            total_cell=layout["total_cell"],
            first_row=layout["first_row"],
            fix=layout["fix"],
        )

        # Rebuild the hierarchy from the group sums
        parent_rows = assign_parents(sheet_rows)
        sheet_rows["parent"] = [
            sheet_rows["material"].iloc[p] if p is not None else None
            for p in parent_rows
        ]
        sheet_rows["top_class"] = find_top_classes(sheet_rows, parent_rows)

        sheet_rows.insert(0, "sheet", code)
        sheet_rows.insert(1, "substream", substream)
        sheet_rows.insert(2, "substream_kind", kind)
        frames.append(sheet_rows)

    tidy = pd.concat(frames, ignore_index=True)
    tidy.insert(0, "year", year)

    if year != 2023:
        return tidy, None
    return tidy, read_flags(workbook)


def flags_clean(flags):
    flags = flags.rename(columns=FLAG_COLUMNS)
    keep = [col for col in FLAG_COLUMNS.values() if col in flags.columns]
    return flags[keep].drop_duplicates("material")


def name_key(name):
    return re.sub(r"[^a-z0-9]+", " ", str(name).lower()).strip()


def attach_flags(tidy, flags):
    aliases = {name_key(a): name_key(b) for a, b in ALIASES.items()}

    flags = flags.copy()
    flags["key"] = flags["material"].map(name_key)
    flags = flags.drop(columns="material").drop_duplicates("key")

    tidy = tidy.copy()
    tidy["key"] = tidy["material"].map(
        lambda name: aliases.get(name_key(name), name_key(name))
    )
    tidy = tidy.merge(flags, on="key", how="left").drop(columns="key")

    flag_cols = [col for col in FLAG_COLUMNS.values() if col != "material"]
    tidy.loc[tidy["row_type"] != "leaf", flag_cols] = np.nan
    return tidy
