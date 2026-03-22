"""Parse a Frappe app's hooks.py to extract metadata WITHOUT importing it.

Uses ast.literal_eval for safe evaluation of dict/list literals found in hooks.py.
"""

import ast
import os
import re


def parse_manifest(app_path: str) -> dict:
    """Read hooks.py from a Frappe app directory and return structured metadata.

    Returns a dict with:
        app_name (str), scheduler_jobs (int), doctypes_modified (list[str]),
        custom_fields_count (int), has_external_apis (bool), fixtures_count (int)
    """
    empty = {
        "app_name": "",
        "scheduler_jobs": 0,
        "doctypes_modified": [],
        "custom_fields_count": 0,
        "has_external_apis": False,
        "fixtures_count": 0,
    }

    hooks_path = _find_hooks(app_path)
    if not hooks_path:
        return empty

    try:
        source = open(hooks_path).read()
    except OSError:
        return empty

    result = dict(empty)
    result["app_name"] = _extract_string_var(source, "app_name")
    result["scheduler_jobs"] = _count_scheduler_events(source)
    result["doctypes_modified"] = _extract_doc_events_doctypes(source)
    result["custom_fields_count"] = _count_dict_keys(source, "doctype_js")
    result["has_external_apis"] = False  # determined by lint, not manifest
    result["fixtures_count"] = _count_list_items(source, "fixtures")
    return result


def _find_hooks(app_path: str) -> str | None:
    """Locate hooks.py inside the app directory.

    Frappe apps have structure: app_path/app_name/hooks.py
    """
    app_path = os.path.abspath(app_path)
    # Try subdirectories first (standard Frappe app layout)
    for entry in os.listdir(app_path):
        candidate = os.path.join(app_path, entry, "hooks.py")
        if os.path.isfile(candidate):
            return candidate
    # Try root level
    root_hooks = os.path.join(app_path, "hooks.py")
    if os.path.isfile(root_hooks):
        return root_hooks
    return None


def _extract_string_var(source: str, var_name: str) -> str:
    """Extract a simple string assignment like: app_name = "value"."""
    pattern = rf'^{var_name}\s*=\s*["\']([^"\']+)["\']'
    match = re.search(pattern, source, re.MULTILINE)
    return match.group(1) if match else ""


def _extract_block(source: str, var_name: str) -> str | None:
    """Extract the full right-hand side of a top-level assignment.

    Handles multi-line dicts and lists by using ast to find balanced braces.
    """
    # Find the assignment start
    pattern = rf'^{var_name}\s*=\s*'
    match = re.search(pattern, source, re.MULTILINE)
    if not match:
        return None

    # Get everything from the value start
    value_start = match.end()
    rest = source[value_start:]

    # Try to parse progressively longer chunks until ast.literal_eval succeeds
    # This handles multi-line dicts/lists
    for i in range(1, len(rest) + 1):
        chunk = rest[:i].strip()
        if not chunk:
            continue
        try:
            ast.literal_eval(chunk)
            return chunk
        except (ValueError, SyntaxError):
            continue

    return None


def _count_scheduler_events(source: str) -> int:
    """Count total scheduled job entries across all frequencies."""
    block = _extract_block(source, "scheduler_events")
    if not block:
        return 0
    try:
        data = ast.literal_eval(block)
    except (ValueError, SyntaxError):
        return 0
    if not isinstance(data, dict):
        return 0
    count = 0
    for value in data.values():
        if isinstance(value, list):
            count += len(value)
        elif isinstance(value, str):
            count += 1
    return count


def _extract_doc_events_doctypes(source: str) -> list[str]:
    """Extract the list of DocType names from doc_events."""
    block = _extract_block(source, "doc_events")
    if not block:
        return []
    try:
        data = ast.literal_eval(block)
    except (ValueError, SyntaxError):
        return []
    if not isinstance(data, dict):
        return []
    return list(data.keys())


def _count_dict_keys(source: str, var_name: str) -> int:
    """Count the number of keys in a dict assignment."""
    block = _extract_block(source, var_name)
    if not block:
        return 0
    try:
        data = ast.literal_eval(block)
    except (ValueError, SyntaxError):
        return 0
    if not isinstance(data, dict):
        return 0
    return len(data)


def _count_list_items(source: str, var_name: str) -> int:
    """Count items in a list assignment."""
    block = _extract_block(source, var_name)
    if not block:
        return 0
    try:
        data = ast.literal_eval(block)
    except (ValueError, SyntaxError):
        return 0
    if not isinstance(data, list):
        return 0
    return len(data)
