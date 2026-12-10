"""Create a SYNTHETIC test file shaped like the Kaggle Campus Recruitment dataset.

215 rows, 15 columns, 148 placed / 67 not placed (the same counts as the SRS reference data),
so TC1/TC5 style checks work. The numbers are random - this is NOT the real Kaggle data.
Row 1 copies the SRS example (student 1, Placed, salary 270000) for TC10.

Run:  python sample_data/make_sample_data.py
Makes: sample_data/sample_placement.csv, .xlsx and .pdf
"""
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent


def build(seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = 215
    clip = lambda x: np.clip(x, 40, 98).round(2)
    df = pd.DataFrame({
        "sl_no": range(1, n + 1),
        "gender": rng.choice(["M", "F"], n, p=[0.65, 0.35]),
        "ssc_p": clip(rng.normal(67, 11, n)),
        "ssc_b": rng.choice(["Central", "Others"], n),
        "hsc_p": clip(rng.normal(66, 11, n)),
        "hsc_b": rng.choice(["Central", "Others"], n),
        "hsc_s": rng.choice(["Commerce", "Science", "Arts"], n, p=[0.53, 0.42, 0.05]),
        "degree_p": clip(rng.normal(66, 7, n)),
        "degree_t": rng.choice(["Comm&Mgmt", "Sci&Tech", "Others"], n, p=[0.67, 0.27, 0.06]),
        "workex": rng.choice(["Yes", "No"], n, p=[0.35, 0.65]),
        "etest_p": clip(rng.uniform(50, 98, n)),
        "specialisation": rng.choice(["Mkt&Fin", "Mkt&HR"], n, p=[0.55, 0.45]),
        "mba_p": clip(rng.normal(62, 5.8, n)),
    })
    latent = ((df.ssc_p - 67) + (df.hsc_p - 66) + (df.degree_p - 66) + (df.mba_p - 62)) / 10 \
        + (df.workex == "Yes") * 0.8 + rng.normal(0, 1.1, n)
    placed = latent.rank(ascending=False) <= 148
    df["status"] = np.where(placed, "Placed", "Not Placed")
    sal = (rng.lognormal(12.55, 0.25, n) / 10000).round() * 10000
    df["salary"] = np.where(placed, sal.clip(200000, 940000), np.nan)

    # row 1 = the SRS example (TC10)
    df.loc[0, ["gender", "ssc_p", "ssc_b", "hsc_p", "hsc_b", "hsc_s", "degree_p", "degree_t",
               "workex", "etest_p", "specialisation", "mba_p", "status", "salary"]] = \
        ["M", 67.0, "Others", 91.0, "Others", "Commerce", 58.0, "Sci&Tech", "No", 55.0, "Mkt&HR", 58.8, "Placed", 270000]
    df.loc[0, "status"] = "Placed"
    # keep exactly 148 placed after editing row 1
    if (df.status == "Placed").sum() != 148:
        extra = df.index[(df.status == "Placed") & (df.index != 0)][-1]
        df.loc[extra, ["status", "salary"]] = ["Not Placed", np.nan]
    return df


def write_pdf(df: pd.DataFrame, path: Path) -> None:
    from reportlab.lib import colors, pagesizes
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle

    data = [list(df.columns)] + df.fillna("").astype(str).values.tolist()
    doc = SimpleDocTemplate(str(path), pagesize=pagesizes.landscape(pagesizes.A4),
                            leftMargin=15, rightMargin=15, topMargin=15, bottomMargin=15)
    t = Table(data, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 6.5)]))
    doc.build([t])


if __name__ == "__main__":
    d = build()
    d.to_csv(OUT / "sample_placement.csv", index=False)
    d.to_excel(OUT / "sample_placement.xlsx", index=False)
    write_pdf(d, OUT / "sample_placement.pdf")
    print(d.status.value_counts().to_dict(), "->", OUT)
