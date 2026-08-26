"""Patient name normalization, filename extraction, and resolution logic."""

from __future__ import annotations

import re
from pathlib import Path

# Case-insensitive pattern to match months or month abbreviations, possibly with year suffixes (e.g. Apr2026, aug2026)
MONTHS_PAT = re.compile(
    r'^(jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|jun(e)?|jul(y)?|aug(ust)?|sep(tember)?|oct(ober)?|nov(ember)?|dec(ember))\d*$',
    re.IGNORECASE
)

# Common generic keywords in medical report filenames that should be ignored
IGNORED_KEYWORDS = {
    "report", "medical", "lab", "lipid", "panel", "diabetic", "check", 
    "blood", "urine", "test", "results", "analysis", "summary", 
    "patient", "health", "history", "records", "pdf", "txt", "docx", "hba1c"
}

def normalize_patient_name(name: str) -> str:
    """
    Normalize a patient name:
    - convert to lowercase
    - replace _ and - with spaces
    - remove unnecessary punctuation (except alphanumeric and spaces)
    - collapse repeated whitespace
    - trim leading/trailing whitespace
    """
    name_low = name.lower()
    # Replace underscores and hyphens with spaces
    name_spaced = name_low.replace('_', ' ').replace('-', ' ')
    # Remove punctuation (keep alphanumeric characters and spaces)
    name_clean = re.sub(r'[^\w\s]|_', '', name_spaced)
    # Collapse multiple spaces and strip
    name_final = re.sub(r'\s+', ' ', name_clean).strip()
    return name_final

def is_ignored_token(token: str) -> bool:
    """Check if a token is a date, month, or generic keyword in filenames."""
    t_low = token.lower()
    # Numeric tokens (like 2026, 07, 21) are ignored
    if t_low.isdigit():
        return True
    # Month names/abbreviations, possibly with digits (e.g. Apr2026) are ignored
    if MONTHS_PAT.match(t_low):
        return True
    # Ignored keywords list
    if t_low in IGNORED_KEYWORDS:
        return True
    return False

def extract_patient_name_from_filename(filename: str) -> str | None:
    """
    Attempt to extract a patient name from a filename.
    Considers leading tokens that are not ignored.
    Requires at least two valid name tokens to avoid ambiguity.
    """
    stem = Path(filename).stem
    # Split by separators: underscore, hyphen, space, dots
    parts = re.split(r'[_–\-\s\.]+', stem)
    
    name_parts = []
    for part in parts:
        if not part:
            continue
        if is_ignored_token(part):
            break
        name_parts.append(part)
        
    if len(name_parts) >= 2:
        return " ".join(name_parts)
    return None

def resolve_patient_name(
    *,
    report_name: str | None,
    filename: str | None,
    manual_name: str | None
) -> str:
    """
    Resolve and validate a patient name based on report name, filename, and manual fallback.
    Raises ValueError on mismatches or resolution failures.
    """
    # Clean manual name from default/null values
    if manual_name:
        manual_name = manual_name.strip()
        if manual_name.lower() in {"", "string", "null", "undefined"}:
            manual_name = None

    filename_name = extract_patient_name_from_filename(filename) if filename else None

    normalized_report = normalize_patient_name(report_name) if report_name else None
    normalized_filename = normalize_patient_name(filename_name) if filename_name else None

    # Case 1 & 4: Both report and filename names exist
    if normalized_report and normalized_filename:
        if normalized_report == normalized_filename:
            # Case 1: Match. Use the report name as the authoritative name (un-normalized).
            return report_name.strip()
        else:
            # Case 4: Mismatch. Raise ValueError.
            raise ValueError(
                f"Patient name mismatch:\n"
                f"filename = {filename_name}\n"
                f"report = {report_name}"
            )
            
    # Case 2: Report contains name, filename does not
    if normalized_report:
        return report_name.strip()
        
    # Case 3: Filename contains name, report does not
    if normalized_filename:
        return filename_name.strip()
        
    # Case 5: Neither has name, fallback to manual_name
    if manual_name and manual_name.strip():
        return manual_name.strip()
        
    raise ValueError("No patient name could be resolved. Please provide patient name.")
