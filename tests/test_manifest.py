"""Tests for nextstar_cli.manifest — hooks.py metadata extraction."""

import pytest


def _write_hooks(tmp_path, content):
    """Write a hooks.py file and return the app directory path."""
    app_dir = tmp_path / "test_app" / "test_app"
    app_dir.mkdir(parents=True)
    (app_dir / "__init__.py").write_text("")
    (app_dir / "hooks.py").write_text(content)
    return str(tmp_path / "test_app")


def test_parses_app_name(tmp_path):
    """Parses app_name from hooks.py."""
    from nextstar_cli.manifest import parse_manifest

    app_path = _write_hooks(tmp_path, 'app_name = "my_cool_app"\n')
    result = parse_manifest(app_path)
    assert result["app_name"] == "my_cool_app"


def test_counts_scheduler_events(tmp_path):
    """Counts scheduler events."""
    from nextstar_cli.manifest import parse_manifest

    hooks = """
app_name = "test_app"

scheduler_events = {
    "hourly": [
        "test_app.tasks.hourly_job",
    ],
    "daily": [
        "test_app.tasks.daily_cleanup",
        "test_app.tasks.daily_sync",
    ],
    "weekly": [
        "test_app.tasks.weekly_report",
    ],
}
"""
    app_path = _write_hooks(tmp_path, hooks)
    result = parse_manifest(app_path)
    assert result["scheduler_jobs"] == 4


def test_lists_doc_events_doctypes(tmp_path):
    """Lists doc_events doctypes."""
    from nextstar_cli.manifest import parse_manifest

    hooks = """
app_name = "test_app"

doc_events = {
    "Sales Invoice": {
        "on_submit": "test_app.events.si_submit",
    },
    "Purchase Invoice": {
        "validate": "test_app.events.pi_validate",
    },
    "Journal Entry": {
        "on_cancel": "test_app.events.je_cancel",
    },
}
"""
    app_path = _write_hooks(tmp_path, hooks)
    result = parse_manifest(app_path)
    assert sorted(result["doctypes_modified"]) == ["Journal Entry", "Purchase Invoice", "Sales Invoice"]


def test_returns_empty_for_missing_hooks(tmp_path):
    """Returns empty dict for missing hooks.py."""
    from nextstar_cli.manifest import parse_manifest

    app_dir = tmp_path / "no_app"
    app_dir.mkdir(parents=True)
    result = parse_manifest(str(app_dir))
    assert result["app_name"] == ""
    assert result["scheduler_jobs"] == 0
    assert result["doctypes_modified"] == []
    assert result["custom_fields_count"] == 0
    assert result["has_external_apis"] is False


def test_counts_doctype_js_entries(tmp_path):
    """Counts doctype_js entries."""
    from nextstar_cli.manifest import parse_manifest

    hooks = """
app_name = "test_app"

doctype_js = {
    "Sales Invoice": "public/js/sales_invoice.js",
    "Purchase Invoice": "public/js/purchase_invoice.js",
    "Journal Entry": "public/js/journal_entry.js",
}
"""
    app_path = _write_hooks(tmp_path, hooks)
    result = parse_manifest(app_path)
    assert result["custom_fields_count"] == 3


def test_counts_fixtures(tmp_path):
    """Counts fixtures entries."""
    from nextstar_cli.manifest import parse_manifest

    hooks = """
app_name = "test_app"

fixtures = [
    "Custom Field",
    "Property Setter",
    {"dt": "Report", "filters": {"module": "test_app"}},
]
"""
    app_path = _write_hooks(tmp_path, hooks)
    result = parse_manifest(app_path)
    assert result["fixtures_count"] == 3
