"""
Filename Sanitization Utility.

Strips dangerous characters and prevents path traversal attacks.
"""

import re
import unicodedata
from pathlib import PurePosixPath


# Maximum filename length (excluding extension)
MAX_FILENAME_LENGTH = 200


def sanitize_filename(filename: str) -> str:
    """
    Sanitize a filename to prevent path traversal and injection attacks.

    Steps:
        1. Unicode normalization (NFKD form).
        2. Strip null bytes and control characters.
        3. Extract basename (prevent path traversal).
        4. Replace dangerous characters.
        5. Truncate to max length.
        6. Ensure non-empty result.

    Args:
        filename: Original filename from upload.

    Returns:
        Sanitized filename string.
    """
    # 1. Normalize unicode to decomposed form and re-encode
    filename = unicodedata.normalize("NFKD", filename)

    # 2. Remove null bytes and control characters (U+0000 to U+001F, U+007F to U+009F)
    filename = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", filename)

    # 3. Extract just the filename — strip any directory components
    #    Handle both Windows and Unix path separators
    filename = filename.replace("\\", "/")
    filename = PurePosixPath(filename).name

    # 4. Separate stem and extension
    stem = PurePosixPath(filename).stem
    ext = PurePosixPath(filename).suffix.lower()

    # 5. Replace any characters that aren't alphanumeric, hyphen, underscore, dot, or space
    stem = re.sub(r"[^\w\s\-.]", "_", stem)

    # 6. Collapse multiple underscores/spaces
    stem = re.sub(r"[\s_]+", "_", stem)

    # 7. Strip leading/trailing underscores and dots
    stem = stem.strip("_.")

    # 8. Truncate stem to max length
    if len(stem) > MAX_FILENAME_LENGTH:
        stem = stem[:MAX_FILENAME_LENGTH]

    # 9. Ensure non-empty
    if not stem:
        stem = "unnamed_document"

    return f"{stem}{ext}"
