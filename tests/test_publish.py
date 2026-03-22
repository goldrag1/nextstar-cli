"""Tests for nextstar_cli.publish — submit app to registry."""

import subprocess
from unittest.mock import MagicMock, patch

import pytest


def _make_app(tmp_path, hooks_content="", python_files=None, with_git=False):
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
    app_root = tmp_path / "test_app"
    if with_git:
        subprocess.run(["git", "init"], cwd=str(app_root), capture_output=True)
        subprocess.run(
            ["git", "remote", "add", "origin", "https://github.com/testuser/test_app.git"],
            cwd=str(app_root),
            capture_output=True,
        )
    return str(app_root)


CLEAN_HOOKS = 'app_name = "test_app"\n'


# ---------------------------------------------------------------------------
# Lint passes -> publish succeeds
# ---------------------------------------------------------------------------


@patch("nextstar_cli.publish.requests.post")
def test_publish_success(mock_post, tmp_path):
    """When lint passes and API returns 200, publish succeeds."""
    from nextstar_cli.publish import run_publish

    app_path = _make_app(tmp_path, hooks_content=CLEAN_HOOKS, with_git=True)

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "message": {"submission_id": "SUB-001", "status": "Under Review"}
    }
    mock_post.return_value = mock_response

    # Should not raise or exit
    run_publish(
        app_path=app_path,
        registry="https://registry.example.com",
        api_key="token abc123:xyz789",
        app_version="1.0.0",
    )

    mock_post.assert_called_once()
    call_kwargs = mock_post.call_args
    assert "submit_app" in call_kwargs[0][0]
    assert call_kwargs[1]["headers"]["Authorization"] == "token abc123:xyz789"
    body = call_kwargs[1]["json"]
    assert body["app_name"] == "test_app"
    assert body["version"] == "1.0.0"
    assert body["github_url"] == "https://github.com/testuser/test_app.git"


# ---------------------------------------------------------------------------
# Lint fails with critical -> publish aborts
# ---------------------------------------------------------------------------


@patch("nextstar_cli.publish.requests.post")
def test_publish_aborts_on_critical_lint(mock_post, tmp_path):
    """When lint finds critical issues, publish aborts and never calls API."""
    from nextstar_cli.publish import run_publish

    app_path = _make_app(
        tmp_path,
        hooks_content=CLEAN_HOOKS,
        python_files={"danger.py": 'import os\nos.system("rm -rf /")\n'},
        with_git=True,
    )

    with pytest.raises(SystemExit) as exc_info:
        run_publish(
            app_path=app_path,
            registry="https://registry.example.com",
            api_key="token abc123:xyz789",
            app_version="1.0.0",
        )

    assert exc_info.value.code == 1
    mock_post.assert_not_called()


# ---------------------------------------------------------------------------
# API error (500) -> prints error message
# ---------------------------------------------------------------------------


@patch("nextstar_cli.publish.requests.post")
def test_publish_api_error(mock_post, tmp_path):
    """When registry API returns 500, publish prints error and exits."""
    from nextstar_cli.publish import run_publish

    app_path = _make_app(tmp_path, hooks_content=CLEAN_HOOKS, with_git=True)

    mock_response = MagicMock()
    mock_response.status_code = 500
    mock_response.text = "Internal Server Error"
    mock_response.ok = False
    mock_post.return_value = mock_response

    with pytest.raises(SystemExit) as exc_info:
        run_publish(
            app_path=app_path,
            registry="https://registry.example.com",
            api_key="token abc123:xyz789",
            app_version="1.0.0",
        )

    assert exc_info.value.code == 1


# ---------------------------------------------------------------------------
# Missing git remote -> graceful error
# ---------------------------------------------------------------------------


def test_publish_missing_git_remote(tmp_path):
    """When no git remote is found, publish exits gracefully."""
    from nextstar_cli.publish import run_publish

    # Create app without git
    app_path = _make_app(tmp_path, hooks_content=CLEAN_HOOKS)

    with pytest.raises(SystemExit) as exc_info:
        run_publish(
            app_path=app_path,
            registry="https://registry.example.com",
            api_key="token abc123:xyz789",
            app_version="1.0.0",
        )

    assert exc_info.value.code == 1


# ---------------------------------------------------------------------------
# run_tests flag -> message about compat testing
# ---------------------------------------------------------------------------


@patch("nextstar_cli.publish.requests.post")
def test_publish_with_test_flag(mock_post, tmp_path, capsys):
    """When --test flag is set, a message about compat testing is printed."""
    from nextstar_cli.publish import run_publish

    app_path = _make_app(tmp_path, hooks_content=CLEAN_HOOKS, with_git=True)

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "message": {"submission_id": "SUB-002", "status": "Under Review"}
    }
    mock_post.return_value = mock_response

    run_publish(
        app_path=app_path,
        registry="https://registry.example.com",
        api_key="token abc123:xyz789",
        app_version="1.0.0",
        run_tests=True,
    )

    captured = capsys.readouterr()
    assert "compat" in captured.out.lower() or "test" in captured.out.lower()
