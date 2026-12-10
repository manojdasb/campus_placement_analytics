class InputError(Exception):
    """A problem with the uploaded file that the user can understand and fix.

    The UI shows str(error) directly (FR2, NFR4), so messages must be plain English.
    """
