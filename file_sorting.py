# file_sorting.py
# ----------------------------
# Move/organize PDFs based on model classification JSON
# ----------------------------

import os
import re
import json
import shutil
from typing import Dict, Any, Optional

# ------------- Utilities ------------- #

def _slugify(text: str, keep_periods: bool = False) -> str:
    """
    Make a string safe for filesystem use.
    - Lowercase
    - Replace spaces with underscores
    - Remove characters not alnum, underscore, dash (and optionally period)
    """
    if text is None:
        return ""
    text = text.strip().lower()
    text = re.sub(r"\s+", "_", text)
    allowed = r"[^a-z0-9._-]" if keep_periods else r"[^a-z0-9_-]"
    return re.sub(allowed, "", text)

def _ensure_pdf_extension(name: str) -> str:
    name = name.strip()
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    return name

def _safe_filename(base_dir: str, filename: str) -> str:
    """
    If filename exists in base_dir, append (1), (2), ... before extension.
    """
    path = os.path.join(base_dir, filename)
    if not os.path.exists(path):
        return path

    stem, ext = os.path.splitext(filename)
    i = 1
    while True:
        candidate = os.path.join(base_dir, f"{stem}({i}){ext}")
        if not os.path.exists(candidate):
            return candidate
        i += 1

def _normpath(path: str) -> str:
    return os.path.normpath(os.path.abspath(path))

def _first_present(d: Dict[str, Any], keys: list[str]) -> Optional[Any]:
    """
    Get the first non-empty value for any of the provided keys (case-insensitive, spaces/underscores normalized).
    """
    if not isinstance(d, dict):
        return None

    # normalize keys in the input dict
    norm_map = {}
    for k, v in d.items():
        nk = re.sub(r"[\s_]+", "", k.strip().lower())
        norm_map[nk] = v

    for k in keys:
        nk = re.sub(r"[\s_]+", "", k.strip().lower())
        if nk in norm_map and norm_map[nk] not in (None, "", []):
            return norm_map[nk]
    return None

# ------------- Core ------------- #

def derive_destination_path(
    classification: Dict[str, Any],
    output_root: str
) -> tuple[str, str]:
    """
    From the classification JSON, build the destination directory and filename.

    Expected (but tolerant) keys from the model:
      - "New suggested name for the file" (string, should end .pdf; we enforce if missing)
      - "domain" (ex: Academics/Work/Personal)
      - "document_type" (ex: Report/Notes/Invoice/Email/Assignment)
      - "project_name" (optional; can be empty)
      - "gtd_category" (ex: Next Actions/Projects/Reference)

    Returns: (dest_dir_abs, dest_file_abs)
    """

    suggested_name = _first_present(classification, [
        "new suggested name for the file",
        "new_name",
        "filename",
        "file_name",
        "name",
    ]) or "document.pdf"

    domain = _first_present(classification, ["domain", "category", "area"]) or "Unsorted"
    doc_type = _first_present(classification, ["document_type", "doctype", "type"]) or "UnknownType"
    project = _first_present(classification, ["project_name", "project", "course"]) or ""
    gtd = _first_present(classification, ["gtd_category", "gtd", "status"]) or "Uncategorized"

    # Clean pieces
    domain_s = _slugify(str(domain))
    doc_type_s = _slugify(str(doc_type))
    project_s = _slugify(str(project))
    gtd_s = _slugify(str(gtd))

    # Ensure .pdf and sanitize suggested filename (keep period for extension)
    suggested_name = _ensure_pdf_extension(str(suggested_name))
    filename_s = _slugify(os.path.splitext(suggested_name)[0], keep_periods=False) + ".pdf"

    # Build directory structure: <output_root>/<domain>/<document_type>/<project_or_misc>/<gtd>
    parts = [output_root, domain_s, doc_type_s]
    parts.append(project_s if project_s else "misc")
    parts.append(gtd_s)
    dest_dir = _normpath(os.path.join(*parts))

    # Final file path (handle collisions later)
    dest_path = os.path.join(dest_dir, filename_s)
    return dest_dir, dest_path

def organize_file(
    pdf_path: str,
    classification: Dict[str, Any],
    output_root: str,
    log_func=print
) -> Optional[str]:
    """
    Move the PDF at pdf_path into a structured folder under output_root based on classification.
    - Creates any missing directories.
    - Renames using the model's suggested name (made filesystem-safe).
    - Avoids overwriting by appending (1), (2), ...

    Returns the absolute destination file path on success, or None on failure.
    """
    try:
        if not isinstance(classification, dict):
            if callable(log_func):
                log_func(f"⚠️ Invalid classification for '{pdf_path}': {classification}")
            return None

        dest_dir, dest_path = derive_destination_path(classification, output_root)
        os.makedirs(dest_dir, exist_ok=True)

        # Avoid collisions
        dest_path = _safe_filename(dest_dir, os.path.basename(dest_path))

        # Move the file
        shutil.move(_normpath(pdf_path), _normpath(dest_path))

        if callable(log_func):
            rel = os.path.relpath(dest_path, _normpath(output_root))
            log_func(f"📦 Moved → {rel}")
        return dest_path
    except Exception as e:
        if callable(log_func):
            log_func(f"❌ Failed to organize '{pdf_path}': {e}")
        return None

def organize_from_config(
    pdf_path: str,
    classification: Dict[str, Any],
    config: Dict[str, Any],
    log_func=print
) -> Optional[str]:
    """
    Convenience wrapper when you have your parsed YAML config handy.
    Uses config['paths']['output'] as the root destination.
    """
    try:
        output_root = config["paths"]["output"]
    except Exception:
        output_root = "output"

    return organize_file(pdf_path, classification, output_root, log_func=log_func)

# ------------- Batch helper (optional) ------------- #

def organize_many(items: list[dict], src_root: str, output_root: str, log_func=print) -> list[dict]:
    """
    Batch move many PDFs.
    items: list of {"filename": "<file.pdf>", "classification": {...}}
    Returns list of {"filename": ..., "moved_to": "<dest or None>"}.
    """
    results = []
    for it in items:
        filename = it.get("filename")
        classification = it.get("classification")
        if not filename:
            results.append({"filename": None, "moved_to": None})
            continue
        pdf_path = os.path.join(src_root, filename)
        moved = organize_file(pdf_path, classification, output_root, log_func=log_func)
        results.append({"filename": filename, "moved_to": moved})
    return results
# file_sorting.py
# ----------------------------
# Move/organize PDFs based on model classification JSON
# ----------------------------

import os
import re
import json
import shutil
from typing import Dict, Any, Optional

# ------------- Utilities ------------- #

def _slugify(text: str, keep_periods: bool = False) -> str:
    """
    Make a string safe for filesystem use.
    - Lowercase
    - Replace spaces with underscores
    - Remove characters not alnum, underscore, dash (and optionally period)
    """
    if text is None:
        return ""
    text = text.strip().lower()
    text = re.sub(r"\s+", "_", text)
    allowed = r"[^a-z0-9._-]" if keep_periods else r"[^a-z0-9_-]"
    return re.sub(allowed, "", text)

def _ensure_pdf_extension(name: str) -> str:
    name = name.strip()
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    return name

def _safe_filename(base_dir: str, filename: str) -> str:
    """
    If filename exists in base_dir, append (1), (2), ... before extension.
    """
    path = os.path.join(base_dir, filename)
    if not os.path.exists(path):
        return path

    stem, ext = os.path.splitext(filename)
    i = 1
    while True:
        candidate = os.path.join(base_dir, f"{stem}({i}){ext}")
        if not os.path.exists(candidate):
            return candidate
        i += 1

def _normpath(path: str) -> str:
    return os.path.normpath(os.path.abspath(path))

def _first_present(d: Dict[str, Any], keys: list[str]) -> Optional[Any]:
    """
    Get the first non-empty value for any of the provided keys (case-insensitive, spaces/underscores normalized).
    """
    if not isinstance(d, dict):
        return None

    # normalize keys in the input dict
    norm_map = {}
    for k, v in d.items():
        nk = re.sub(r"[\s_]+", "", k.strip().lower())
        norm_map[nk] = v

    for k in keys:
        nk = re.sub(r"[\s_]+", "", k.strip().lower())
        if nk in norm_map and norm_map[nk] not in (None, "", []):
            return norm_map[nk]
    return None

# ------------- Core ------------- #

def derive_destination_path(
    classification: Dict[str, Any],
    output_root: str
) -> tuple[str, str]:
    """
    From the classification JSON, build the destination directory and filename.

    Expected (but tolerant) keys from the model:
      - "New suggested name for the file" (string, should end .pdf; we enforce if missing)
      - "domain" (ex: Academics/Work/Personal)
      - "document_type" (ex: Report/Notes/Invoice/Email/Assignment)
      - "project_name" (optional; can be empty)
      - "gtd_category" (ex: Next Actions/Projects/Reference)

    Returns: (dest_dir_abs, dest_file_abs)
    """

    suggested_name = _first_present(classification, [
        "new suggested name for the file",
        "new_name",
        "filename",
        "file_name",
        "name",
    ]) or "document.pdf"

    domain = _first_present(classification, ["domain", "category", "area"]) or "Unsorted"
    doc_type = _first_present(classification, ["document_type", "doctype", "type"]) or "UnknownType"
    project = _first_present(classification, ["project_name", "project", "course"]) or ""
    gtd = _first_present(classification, ["gtd_category", "gtd", "status"]) or "Uncategorized"

    # Clean pieces
    domain_s = _slugify(str(domain))
    doc_type_s = _slugify(str(doc_type))
    project_s = _slugify(str(project))
    gtd_s = _slugify(str(gtd))

    # Ensure .pdf and sanitize suggested filename (keep period for extension)
    suggested_name = _ensure_pdf_extension(str(suggested_name))
    filename_s = _slugify(os.path.splitext(suggested_name)[0], keep_periods=False) + ".pdf"

    # Build directory structure: <output_root>/<domain>/<document_type>/<project_or_misc>/<gtd>
    parts = [output_root, domain_s, doc_type_s]
    parts.append(project_s if project_s else "misc")
    parts.append(gtd_s)
    dest_dir = _normpath(os.path.join(*parts))

    # Final file path (handle collisions later)
    dest_path = os.path.join(dest_dir, filename_s)
    return dest_dir, dest_path

def organize_file(
    pdf_path: str,
    classification: Dict[str, Any],
    output_root: str,
    log_func=print
) -> Optional[str]:
    """
    Move the PDF at pdf_path into a structured folder under output_root based on classification.
    - Creates any missing directories.
    - Renames using the model's suggested name (made filesystem-safe).
    - Avoids overwriting by appending (1), (2), ...

    Returns the absolute destination file path on success, or None on failure.
    """
    try:
        if not isinstance(classification, dict):
            if callable(log_func):
                log_func(f"⚠️ Invalid classification for '{pdf_path}': {classification}")
            return None

        dest_dir, dest_path = derive_destination_path(classification, output_root)
        os.makedirs(dest_dir, exist_ok=True)

        # Avoid collisions
        dest_path = _safe_filename(dest_dir, os.path.basename(dest_path))

        # Move the file
        shutil.move(_normpath(pdf_path), _normpath(dest_path))

        if callable(log_func):
            rel = os.path.relpath(dest_path, _normpath(output_root))
            log_func(f"📦 Moved → {rel}")
        return dest_path
    except Exception as e:
        if callable(log_func):
            log_func(f"❌ Failed to organize '{pdf_path}': {e}")
        return None

def organize_from_config(
    pdf_path: str,
    classification: Dict[str, Any],
    config: Dict[str, Any],
    log_func=print
) -> Optional[str]:
    """
    Convenience wrapper when you have your parsed YAML config handy.
    Uses config['paths']['output'] as the root destination.
    """
    try:
        output_root = config["paths"]["output"]
    except Exception:
        output_root = "output"

    return organize_file(pdf_path, classification, output_root, log_func=log_func)

# ------------- Batch helper (optional) ------------- #

def organize_many(items: list[dict], src_root: str, output_root: str, log_func=print) -> list[dict]:
    """
    Batch move many PDFs.
    items: list of {"filename": "<file.pdf>", "classification": {...}}
    Returns list of {"filename": ..., "moved_to": "<dest or None>"}.
    """
    results = []
    for it in items:
        filename = it.get("filename")
        classification = it.get("classification")
        if not filename:
            results.append({"filename": None, "moved_to": None})
            continue
        pdf_path = os.path.join(src_root, filename)
        moved = organize_file(pdf_path, classification, output_root, log_func=log_func)
        results.append({"filename": filename, "moved_to": moved})
    return results