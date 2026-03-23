import json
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
        "safety_labels": json.dumps(safety_labels) if isinstance(safety_labels, dict) else safety_labels,
    }
    headers = {
        "X-Api-Key": api_key,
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
    submission_id = message.get("submission") or message.get("submission_id", "N/A")
    status = message.get("status", "N/A")

    click.echo(click.style("\nSubmitted successfully!", fg="green", bold=True))
    click.echo(f"  Submission ID: {submission_id}")
    click.echo(f"  Status:        {status}")


def run_publish_archive(
    archive_path: str,
    registry: str,
    api_key: str,
    app_version: str,
    price: float = 0,
) -> None:
    """Upload a .tar.gz archive to the registry for private distribution.

    Validates the archive format and size, then uploads via multipart form
    to the registry's upload_app_archive endpoint.
    """
    import os

    if not archive_path.endswith(".tar.gz"):
        click.echo(click.style("Archive must be .tar.gz format", fg="red"))
        sys.exit(1)

    file_size = os.path.getsize(archive_path)
    if file_size > 100 * 1024 * 1024:
        click.echo(click.style("Archive too large (max 100MB)", fg="red"))
        sys.exit(1)

    # Extract app_name from archive filename (e.g. "my_app-1.0.0.tar.gz" -> "my_app")
    basename = os.path.basename(archive_path)
    app_name = basename.replace(".tar.gz", "").rsplit("-", 1)[0]

    click.echo(click.style(f"Uploading {basename} ({file_size // 1024}KB)...", bold=True))

    # Upload via multipart form
    url = f"{registry.rstrip('/')}/api/method/nextstar_registry.nextstar_registry.api.upload_app_archive"
    with open(archive_path, "rb") as f:
        files = {"archive": (basename, f, "application/gzip")}
        data = {"app_name": app_name, "version": app_version, "price": str(price)}
        headers = {"X-Api-Key": api_key}

        try:
            resp = requests.post(url, files=files, data=data, headers=headers, timeout=120)
        except requests.RequestException as exc:
            click.echo(click.style(f"\nUpload failed: {exc}", fg="red", bold=True))
            sys.exit(1)

    if resp.status_code == 200:
        result = resp.json().get("message", {})
        click.echo(click.style("\nUpload successful!", fg="green", bold=True))
        click.echo(f"  App:     {app_name}")
        click.echo(f"  Version: {app_version}")
        click.echo(f"  Hash:    {result.get('hash', 'N/A')}")
        click.echo(f"  Price:   ${price}" if price else "  Price:   Free")
    else:
        click.echo(click.style(f"\nUpload failed: {resp.text[:200]}", fg="red"))
        sys.exit(1)

