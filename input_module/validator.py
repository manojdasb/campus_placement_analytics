"""File-level checks (FR2): type, size, and that the table is usable."""
from core.config import ALLOWED_EXTENSIONS, MAX_UPLOAD_MB

from .errors import InputError


def validate_file(file_name: str, size_bytes: int) -> None:
    """Check type and size BEFORE reading the file. Raises InputError with a clear message."""
    ext = "." + file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(e.upper().lstrip(".") for e in ALLOWED_EXTENSIONS)
        raise InputError(f"'{file_name}' is not a supported file type. Please upload one of: {allowed}.")
    if size_bytes == 0:
        raise InputError("The file is empty.")
    if size_bytes > MAX_UPLOAD_MB * 1024 * 1024:
        raise InputError(
            f"The file is {size_bytes / 1024 / 1024:.1f} MB. The maximum allowed size is {MAX_UPLOAD_MB} MB."
        )


def validate_mapping(mapping: dict) -> None:
    """Check the required columns are matched (after the user has had a chance to correct them).

    mapping: {canonical_field: source_column_or_None}
    """
    if not mapping.get("status"):
        raise InputError(
            "No placement status column was found. The file must have a column that shows whether "
            "each student was Placed or Not Placed (for example 'status')."
        )
