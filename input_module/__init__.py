"""Input module: file upload -> validate -> read -> match columns -> clean -> store."""
from .errors import InputError
from .pipeline import IngestResult, PreparedFile, ingest_file, prepare_upload, process_upload

__all__ = ["InputError", "IngestResult", "PreparedFile", "ingest_file", "prepare_upload", "process_upload"]
