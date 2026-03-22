"""Tests for nextstar_cli.lint — standalone security scanner."""

import json
import os

import pytest


def _make_app(tmp_path, hooks_content="", python_files=None):
    """Create a minimal Frappe app directory for testing."""
    app_dir = tmp_path / "test_app" / "test_app"
    app_dir.mkdir(parents=True)
    (app_dir / "__init__.py").write_text("")
    (app_dir / "hooks.py").write_text(hooks_content)
    if python_files:
        for rel_path, content in python_files.items():
            fp = app_dir / rel_path
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(content)
    return str(tmp_path / "test_app")


# ---------------------------------------------------------------------------
# Clean code
# ---------------------------------------------------------------------------


def test_clean_code_no_findings(tmp_path):
    """Clean code produces no findings."""
    from nextstar_cli.lint import run_lint_internal

    app_path = _make_app(tmp_path, hooks_content='app_name = "test_app"\n', python_files={
        "module/clean.py": "def hello():\n    return 'world'\n",
    })
    result = run_lint_internal(app_path)
    assert result["findings"] == []
    assert result["has_critical"] is False


# ---------------------------------------------------------------------------
# Critical findings
# ---------------------------------------------------------------------------


def test_os_system_critical(tmp_path):
    """Code with os.system() produces critical finding."""
    from nextstar_cli.lint import run_lint_internal

    app_path = _make_app(tmp_path, hooks_content='app_name = "test_app"\n', python_files={
        "danger.py": 'import os\nos.system("rm -rf /")\n',
    })
    result = run_lint_internal(app_path)
    criticals = [f for f in result["findings"] if f["severity"] == "critical"]
    assert len(criticals) >= 1
    assert any("os.system" in f["message"] for f in criticals)
    assert result["has_critical"] is True


def test_eval_critical(tmp_path):
    """Code with eval(x) produces critical finding."""
    from nextstar_cli.lint import run_lint_internal

    app_path = _make_app(tmp_path, hooks_content='app_name = "test_app"\n', python_files={
        "danger.py": "x = eval(input())\n",
    })
    result = run_lint_internal(app_path)
    criticals = [f for f in result["findings"] if f["severity"] == "critical"]
    assert any("eval()" in f["message"] for f in criticals)


def test_exec_critical(tmp_path):
    """Code with exec(y) produces critical finding."""
    from nextstar_cli.lint import run_lint_internal

    app_path = _make_app(tmp_path, hooks_content='app_name = "test_app"\n', python_files={
        "danger.py": "exec(some_code)\n",
    })
    result = run_lint_internal(app_path)
    criticals = [f for f in result["findings"] if f["severity"] == "critical"]
    assert any("exec()" in f["message"] for f in criticals)


def test_subprocess_shell_true_critical(tmp_path):
    """Code with subprocess.run(cmd, shell=True) produces critical finding."""
    from nextstar_cli.lint import run_lint_internal

    app_path = _make_app(tmp_path, hooks_content='app_name = "test_app"\n', python_files={
        "danger.py": 'import subprocess\nsubprocess.run(cmd, shell=True)\n',
    })
    result = run_lint_internal(app_path)
    criticals = [f for f in result["findings"] if f["severity"] == "critical"]
    assert any("subprocess" in f["message"] for f in criticals)


# ---------------------------------------------------------------------------
# Warning findings
# ---------------------------------------------------------------------------


def test_frappe_sql_fstring_warning(tmp_path):
    """Code with frappe.db.sql(f"SELECT ...") produces warning."""
    from nextstar_cli.lint import run_lint_internal

    app_path = _make_app(tmp_path, hooks_content='app_name = "test_app"\n', python_files={
        "query.py": 'result = frappe.db.sql(f"SELECT * FROM `tabUser` WHERE name={name}")\n',
    })
    result = run_lint_internal(app_path)
    warnings = [f for f in result["findings"] if f["severity"] == "warning"]
    assert any("sql" in f["message"].lower() for f in warnings)


# ---------------------------------------------------------------------------
# Info findings
# ---------------------------------------------------------------------------


def test_requests_get_info(tmp_path):
    """Code with requests.get(...) produces info finding."""
    from nextstar_cli.lint import run_lint_internal

    app_path = _make_app(tmp_path, hooks_content='app_name = "test_app"\n', python_files={
        "api.py": 'import requests\nresponse = requests.get("https://example.com")\n',
    })
    result = run_lint_internal(app_path)
    infos = [f for f in result["findings"] if f["severity"] == "info"]
    assert any("HTTP request" in f["message"] for f in infos)


# ---------------------------------------------------------------------------
# JSON output format
# ---------------------------------------------------------------------------


def test_json_output_valid(tmp_path, capsys):
    """JSON output format produces valid JSON."""
    from nextstar_cli.lint import run_lint

    app_path = _make_app(tmp_path, hooks_content='app_name = "test_app"\n', python_files={
        "danger.py": 'import os\nos.system("whoami")\n',
    })
    # run_lint calls sys.exit, so we catch SystemExit
    with pytest.raises(SystemExit):
        run_lint(app_path, output_format="json")
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert "findings" in data
    assert "safety_labels" in data
    assert "summary" in data
    assert "has_critical" in data
    assert isinstance(data["findings"], list)


# ---------------------------------------------------------------------------
# Safety labels from hooks.py
# ---------------------------------------------------------------------------


def test_safety_labels_from_hooks(tmp_path):
    """Safety labels are generated from hooks.py."""
    from nextstar_cli.lint import run_lint_internal

    hooks = """
app_name = "my_app"

scheduler_events = {
    "hourly": ["my_app.tasks.run_hourly"],
    "daily": ["my_app.tasks.run_daily"],
}

doc_events = {
    "Sales Invoice": {
        "on_submit": "my_app.events.on_submit",
    },
    "Purchase Invoice": {
        "validate": "my_app.events.validate",
    },
}

doctype_js = {
    "Sales Invoice": "public/js/sales_invoice.js",
}

fixtures = [
    "Custom Field",
    "Property Setter",
]
"""
    app_path = _make_app(tmp_path, hooks_content=hooks)
    result = run_lint_internal(app_path)
    labels = result["safety_labels"]
    assert labels["scheduler_jobs"] == 2
    assert "Sales Invoice" in labels["doctypes_modified"]
    assert "Purchase Invoice" in labels["doctypes_modified"]
    assert labels["custom_fields"] >= 0
    assert isinstance(labels["external_apis"], bool)
