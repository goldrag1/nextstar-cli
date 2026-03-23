"""Tests for nextstar_cli.init_ci — GitHub Actions workflow scaffolding."""

import pytest

from nextstar_cli.init_ci import run_init_ci


def _make_app(tmp_path, app_name="test_app"):
    """Create a minimal Frappe app directory with hooks.py."""
    app_dir = tmp_path / app_name / app_name
    app_dir.mkdir(parents=True)
    (app_dir / "__init__.py").write_text("")
    (app_dir / "hooks.py").write_text(f'app_name = "{app_name}"\n')
    return str(tmp_path / app_name)


def test_generates_workflow_at_correct_path(tmp_path):
    """Creates .github/workflows/nextstar-publish.yml."""
    app_path = _make_app(tmp_path)
    run_init_ci(app_path)

    workflow = tmp_path / "test_app" / ".github" / "workflows" / "nextstar-publish.yml"
    assert workflow.exists()
    content = workflow.read_text()
    assert "name: Nextstar Publish" in content
    assert "nextstar lint" in content
    assert "nextstar publish" in content


def test_reads_app_name_from_hooks(tmp_path):
    """Validates that hooks.py is read (errors if no app_name)."""
    import click

    # Create app dir without hooks.py
    app_dir = tmp_path / "bad_app"
    app_dir.mkdir()

    with pytest.raises(click.ClickException, match="Could not read app_name"):
        run_init_ci(str(app_dir))


def test_refuses_to_overwrite_without_force(tmp_path):
    """Errors if workflow already exists and --force not set."""
    import click

    app_path = _make_app(tmp_path)
    run_init_ci(app_path)

    with pytest.raises(click.ClickException, match="already exists"):
        run_init_ci(app_path)


def test_force_overwrites_existing_file(tmp_path):
    """--force overwrites an existing workflow file."""
    app_path = _make_app(tmp_path)

    # Create initial workflow with different content
    workflow_dir = tmp_path / "test_app" / ".github" / "workflows"
    workflow_dir.mkdir(parents=True)
    workflow_file = workflow_dir / "nextstar-publish.yml"
    workflow_file.write_text("old content")

    run_init_ci(app_path, force=True)

    content = workflow_file.read_text()
    assert "name: Nextstar Publish" in content
    assert "old content" not in content


def test_creates_github_workflows_directory(tmp_path):
    """Creates .github/workflows/ directory if it doesn't exist."""
    app_path = _make_app(tmp_path)
    github_dir = tmp_path / "test_app" / ".github"
    assert not github_dir.exists()

    run_init_ci(app_path)

    assert (tmp_path / "test_app" / ".github" / "workflows").is_dir()
