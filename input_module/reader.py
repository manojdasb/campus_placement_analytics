"""Step 1 of the analysis agent: read the uploaded file and extract the table (FR1)."""
import io

import pandas as pd

from .errors import InputError


def read_table(file_name: str, data: bytes) -> pd.DataFrame:
    """Return the raw table as a DataFrame of strings/numbers, whatever the format."""
    ext = _extension(file_name)
    try:
        if ext == ".csv":
            df = _read_csv(data)
        elif ext == ".xlsx":
            df = _read_xlsx(data)
        elif ext == ".pdf":
            df = _read_pdf(data)
        else:
            raise InputError(f"Unsupported file type '{ext}'.")
    except InputError:
        raise
    except Exception as exc:  # corrupt files must never crash the app (NFR4)
        raise InputError(
            f"The file could not be read. It may be damaged or not a real {ext[1:].upper()} file. ({exc})"
        ) from exc

    df = _tidy_raw(df)
    if df.empty:
        raise InputError("The file has no data rows.")
    return df


def _extension(file_name: str) -> str:
    return "." + file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""


def _read_csv(data: bytes) -> pd.DataFrame:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(data), encoding=enc, sep=None, engine="python")
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError:
            raise InputError("The CSV file is empty.")
    raise InputError("The CSV text encoding is not recognised.")


def _read_xlsx(data: bytes) -> pd.DataFrame:
    sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, engine="openpyxl")
    for name, df in sheets.items():  # first sheet that actually has data
        if not df.dropna(how="all").empty:
            return df
    raise InputError("The Excel file has no data in any sheet.")


def _read_pdf(data: bytes) -> pd.DataFrame:
    import pdfplumber

    rows, header = [], None
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                for row in table:
                    cells = [(c or "").strip().replace("\n", " ") for c in row]
                    if not any(cells):
                        continue
                    if header is None:
                        header = cells
                    elif cells == header:  # header repeated on each page
                        continue
                    else:
                        rows.append(cells)
    if header is None or not rows:
        raise InputError(
            "No table with selectable text was found in the PDF. "
            "Scanned images are not supported - please upload a text-based PDF, CSV or XLSX."
        )
    width = len(header)
    rows = [(r + [""] * width)[:width] for r in rows]
    return pd.DataFrame(rows, columns=header)


def _tidy_raw(df: pd.DataFrame) -> pd.DataFrame:
    """Drop blank rows/columns and make headers clean unique strings."""
    df = df.dropna(how="all").dropna(axis=1, how="all")
    df.columns = [str(c).strip() for c in df.columns]
    df = df.loc[:, [not c.lower().startswith("unnamed:") for c in df.columns]]
    # make repeated header names unique so later steps never get a DataFrame by mistake
    seen, cols = {}, []
    for c in df.columns:
        seen[c] = seen.get(c, 0) + 1
        cols.append(c if seen[c] == 1 else f"{c}_{seen[c]}")
    df.columns = cols
    return df.reset_index(drop=True)
