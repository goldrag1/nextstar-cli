"""Publish a Frappe app to the Nextstar registry.

Lints the app, generates safety labels, and submits metadata to the registry API.
"""

import subprocess
import sys

import click
import requests

from nextstar_cli.lint import run_lint_internal
from nextstar_cli.manifest import parse_manifest


def _get_git_remote_url(app_path: str) -> str | None:
    """Extract the origin remote URL from the app's git repo."""
    try:
        result = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=app_path,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except FileNotFoundError:
        pass
    return None


def run_publish(
    app_path: str,
    registry: str,
    api_key: str,
    app_version: str,
    run_tests: bool = False,
) -> None:
    """Lint, generate safety labels, and submit app to the Nextstar registry.

    Exits with code 1 if lint finds critical issues, git remote is missing,
    or the registry API returns an error.
    """
    # Step 1: Run lint
    click.echo(click.style("Running lint scan...", bold=True))
    lint_result = run_lint_internal(app_path)

    findings = lint_result["findings"]
    safety_labels = lint_result["safety_labels"]
    has_critical = lint_result["has_critical"]

    # Print summary
    click.echo(f"  {lint_result['summary']}")

    if has_critical:
        click.echo(click.style(
            "\nPublish aborted: critical security issues found. Fix them before publishing.",
            fg="red",
            bold=True,
        ))
        for f in findings:
            if f["severity"] == "critical":
                click.echo(click.style(f"  [CRITICAL] {f['file']}:{f['line']} — {f['message']}", fg="red"))
        sys.exit(1)

    # Step 2: Parse manifest
    manifest = parse_manifest(app_path)
    app_name = manifest["app_name"] or "unknown"

    # Step 3: Get git remote URL
    github_url = _get_git_remote_url(app_path)
    if not github_url:
        click.echo(click.style(
            "\nPublish aborted: no git remote 'origin' found. "
            "Add a remote with: git remote add origin <url>",
            fg="red",
            bold=True,
        ))
        sys.exit(1)

    # Step 4: Submit to registry
    click.echo(click.style(f"\nPublishing {app_name} v{app_version}...", bold=True))

    api_url = f"{registry.rstrip('/')}/api/method/nextstar_registry.nextstar_registry.api.submit_app"
    payload = {
        "app_name": app_name,
        "github_url": github_url,
        "version": app_version,
        "description": "",
        "category": "",
        "safety_labels": safety_labels,
    }
    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(api_url, json=payload, headers=headers, timeout=30)
    except requests.RequestException as exc:
        click.echo(click.style(f"\nRegistry request failed: {exc}", fg="red", bold=True))
        sys.exit(1)

    if response.status_code != 200:
        click.echo(click.style(
            f"\nRegistry returned error {response.status_code}: {response.text}",
            fg="red",
            bold=True,
        ))
        sys.exit(1)

    data = response.json()
    message = data.get("message", {})
    submission_id = message.get("submission_id", "N/A")
    status = message.get("status", "N/A")

    click.echo(click.style("\nSubmitted successfully!", fg="green", bold=True))
    click.echo(f"  Submission ID: {submission_id}")
    click.echo(f"  Status:        {status}")

    # Step 5: Compatibility testing (placeholder)
    if run_tests:
        click.echo(click.style(
            "\nCompat testing: would trigger GitHub Actions workflow for compatibility tests. "
            "(Full GitHub API integration is planned for a future release.)",
            fg="cyan",
        ))
