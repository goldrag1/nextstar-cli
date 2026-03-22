"""Helper utilities for nextstar CLI. No Frappe dependency."""

import os
import re

GITHUB_URL_RE = re.compile(r"^https://github\.com/[\w.\-]+/[\w.\-]+/?$")

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".bak"}


def validate_github_url(url: str) -> bool:
    """Validate that url is a proper GitHub repository URL (https://github.com/owner/repo)."""
    return bool(GITHUB_URL_RE.match(url))


def walk_python_files(app_path: str):
    """Yield (absolute_filepath, relative_path) for every .py file under app_path.

    Skips .git, __pycache__, node_modules, and .bak directories.
    """
    app_path = os.path.abspath(app_path)
    for dirpath, dirnames, filenames in os.walk(app_path):
        # Modify dirnames in-place to skip unwanted directories
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.endswith(".bak")]
        for filename in filenames:
            if filename.endswith(".py"):
                full_path = os.path.join(dirpath, filename)
                rel_path = os.path.relpath(full_path, app_path)
                yield full_path, rel_path
