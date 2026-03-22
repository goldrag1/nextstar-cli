"""Standalone security scanner for Frappe apps. No Frappe dependency.

This module is the single source of truth for lint patterns.
The local app's safety_scanner.py should import from here.
"""

import json
import re
import sys

import click

from nextstar_cli.manifest import parse_manifest
from nextstar_cli.utils import walk_python_files

# ---------------------------------------------------------------------------
# Canonical lint patterns — single source of truth
# ---------------------------------------------------------------------------

SECURITY_PATTERNS = [
    (r"\bos\.system\s*\(", "critical", "security", "os.system() call detected — allows arbitrary command execution"),
    (r"\bos\.popen\s*\(", "critical", "security", "os.popen() call detected — allows arbitrary command execution"),
    (r"\beval\s*\(", "critical", "security", "eval() call detected — allows arbitrary code execution"),
    (r"\bexec\s*\(", "critical", "security", "exec() call detected — allows arbitrary code execution"),
    (r"subprocess\.\w+\(.*shell\s*=\s*True", "critical", "security", "subprocess with shell=True — command injection risk"),
    (
        r"frappe\.db\.sql\s*\(\s*f['\"]",
        "warning",
        "security",
        "f-string in frappe.db.sql() — SQL injection risk, use parameterized queries",
    ),
    (
        r"frappe\.db\.sql\s*\(\s*['\"].*%s.*%\s*\(",
        "warning",
        "security",
        "String formatting in frappe.db.sql() — SQL injection risk",
    ),
    (r"__import__\s*\(", "warning", "security", "__import__() detected — dynamic import may load malicious modules"),
]

PRIVACY_PATTERNS = [
    (r"\brequests\.\w+\s*\(", "info", "privacy", "External HTTP request detected — app makes outbound network calls"),
    (r"\burllib\.\w+\.\w+\s*\(", "info", "privacy", "External HTTP request via urllib — app makes outbound network calls"),
    (r"\bhttpx\.\w+\s*\(", "info", "privacy", "External HTTP request via httpx — app makes outbound network calls"),
]

ALL_PATTERNS = SECURITY_PATTERNS + PRIVACY_PATTERNS

# Pre-compile patterns for performance
_COMPILED_PATTERNS = [(re.compile(pat), sev, cat, msg) for pat, sev, cat, msg in ALL_PATTERNS]

# Severity display colors
_SEVERITY_STYLES = {
    "critical": {"fg": "red", "bold": True},
    "warning": {"fg": "yellow"},
    "info": {"fg": "blue"},
}


def run_lint_internal(app_path: str) -> dict:
    """Scan app_path and return structured results dict.

    Returns:
        {
            "findings": [{file, line, severity, category, message}, ...],
            "safety_labels": {doctypes_modified, custom_fields, scheduler_jobs, external_apis},
            "summary": str,
            "has_critical": bool,
        }
    """
    findings = []

    for filepath, rel_path in walk_python_files(app_path):
        try:
            with open(filepath) as f:
                lines = f.readlines()
        except OSError:
            continue

        for line_no, line in enumerate(lines, start=1):
            for compiled_re, severity, category, message in _COMPILED_PATTERNS:
                if compiled_re.search(line):
                    findings.append({
                        "file": rel_path,
                        "line": line_no,
                        "severity": severity,
                        "category": category,
                        "message": message,
                    })

    # Parse manifest for safety labels
    manifest = parse_manifest(app_path)

    # Determine if app makes external API calls based on findings
    has_external_apis = any(f["category"] == "privacy" for f in findings)

    safety_labels = {
        "doctypes_modified": manifest["doctypes_modified"],
        "custom_fields": manifest["custom_fields_count"],
        "scheduler_jobs": manifest["scheduler_jobs"],
        "external_apis": has_external_apis,
    }

    has_critical = any(f["severity"] == "critical" for f in findings)

    # Build summary
    counts = {"critical": 0, "warning": 0, "info": 0}
    for f in findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    summary = f"{counts['critical']} critical, {counts['warning']} warning, {counts['info']} info"

    return {
        "findings": findings,
        "safety_labels": safety_labels,
        "summary": summary,
        "has_critical": has_critical,
    }


def run_lint(app_path: str, output_format: str = "text") -> None:
    """Run lint and output results. Exits with code 1 if critical issues found."""
    result = run_lint_internal(app_path)

    if output_format == "json":
        print(json.dumps(result, indent=2))
    else:
        _print_text_output(result)

    sys.exit(1 if result["has_critical"] else 0)


def _print_text_output(result: dict) -> None:
    """Print colored text output to stdout."""
    findings = result["findings"]
    labels = result["safety_labels"]

    if not findings:
        click.echo(click.style("No issues found.", fg="green", bold=True))
    else:
        click.echo(click.style(f"\nFound {len(findings)} issue(s):\n", bold=True))
        for f in findings:
            style = _SEVERITY_STYLES.get(f["severity"], {})
            severity_tag = click.style(f"[{f['severity'].upper()}]", **style)
            click.echo(f"  {severity_tag} {f['file']}:{f['line']} — {f['message']}")

    # Safety labels
    click.echo(click.style("\nSafety Labels:", bold=True))
    click.echo(f"  DocTypes modified: {', '.join(labels['doctypes_modified']) or 'none'}")
    click.echo(f"  Custom fields:    {labels['custom_fields']}")
    click.echo(f"  Scheduler jobs:   {labels['scheduler_jobs']}")
    click.echo(f"  External APIs:    {'yes' if labels['external_apis'] else 'no'}")

    click.echo(f"\nSummary: {result['summary']}")
