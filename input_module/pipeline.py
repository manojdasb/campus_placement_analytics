"""The input agent: the only functions the UI (or another module) needs to call.

    prepared = prepare_upload(file_name, file_bytes)      # validate + read + detect columns
    # ... user may correct prepared.detection.mapping (FR4) ...
    result   = process_upload(prepared, mapping)          # validate mapping + clean + store
    result.upload_id                                      # hand this to the dashboard

or in one go:  ingest_file(file_name, file_bytes)
"""
from dataclasses import dataclass

import pandas as pd

from .cleaner import CleanSummary, clean
from .column_mapper import MappingResult, detect_columns
from .errors import InputError
from .loader import store
from .reader import read_table
from .validator import validate_file, validate_mapping


@dataclass
class PreparedFile:
    file_name: str
    file_type: str
    raw: pd.DataFrame
    detection: MappingResult


@dataclass
class IngestResult:
    upload_id: int
    summary: CleanSummary
    clean_df: pd.DataFrame


def prepare_upload(file_name: str, data: bytes) -> PreparedFile:
    """Steps 1-2 of the agent: check the file, extract the table, detect/match columns."""
    validate_file(file_name, len(data))
    raw = read_table(file_name, data)
    return PreparedFile(
        file_name=file_name,
        file_type=file_name.rsplit(".", 1)[-1].lower(),
        raw=raw,
        detection=detect_columns(raw),
    )


def process_upload(prepared: PreparedFile, mapping: dict | None = None, db_path=None) -> IngestResult:
    """Steps 3 of the agent: clean the data and save it. `mapping` overrides the detected one."""
    mapping = dict(mapping or prepared.detection.mapping)
    _check_mapping(mapping, prepared.raw)
    validate_mapping(mapping)
    clean_df, summary = clean(prepared.raw, mapping)
    upload_id = store(clean_df, prepared.file_name, prepared.file_type, db_path)
    return IngestResult(upload_id=upload_id, summary=summary, clean_df=clean_df)


def ingest_file(file_name: str, data: bytes, mapping: dict | None = None, db_path=None) -> IngestResult:
    return process_upload(prepare_upload(file_name, data), mapping, db_path)


def _check_mapping(mapping: dict, raw: pd.DataFrame) -> None:
    cols = [c for c in mapping.values() if c]
    unknown = [c for c in cols if c not in raw.columns]
    if unknown:
        raise InputError(f"Column(s) not found in the file: {', '.join(unknown)}.")
    dupes = {c for c in cols if cols.count(c) > 1}
    if dupes:
        raise InputError(f"The same file column is matched to more than one field: {', '.join(sorted(dupes))}.")
