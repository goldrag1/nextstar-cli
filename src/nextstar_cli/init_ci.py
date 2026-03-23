"""Scaffold a GitHub Actions workflow for auto-publish on tag push."""

import os

import click

from nextstar_cli.manifest import parse_manifest

WORKFLOW_TEMPLATE = """# Scaffolded by nextstar init-ci
name: Nextstar Publish
on:
  push:
    tags: ['v*']

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install nextstar-cli
        run: pip install nextstar-cli
      - name: Lint
        run: nextstar lint .

  publish:
    needs: lint
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install nextstar-cli
        run: pip install nextstar-cli
      - name: Publish to registry
        run: nextstar publish . --registry "$REGISTRY_URL" --api-key "$API_KEY" --version "${{GITHUB_REF_NAME#v}}"
        env:
          REGISTRY_URL: ${{{{ secrets.NEXTSTAR_REGISTRY_URL }}}}
          API_KEY: ${{{{ secrets.NEXTSTAR_API_KEY }}}}
"""


def run_init_ci(app_path: str, registry_url: str | None = None, force: bool = False):
    """Generate .github/workflows/nextstar-publish.yml for the given Frappe app."""
    app_path = os.path.abspath(app_path)

    manifest = parse_manifest(app_path)
    app_name = manifest.get("app_name", "")
    if not app_name:
        raise click.ClickException(f"Could not read app_name from hooks.py in {app_path}")

    workflow_dir = os.path.join(app_path, ".github", "workflows")
    workflow_path = os.path.join(workflow_dir, "nextstar-publish.yml")

    if os.path.exists(workflow_path) and not force:
        raise click.ClickException(
            f"{workflow_path} already exists. Use --force to overwrite."
        )

    os.makedirs(workflow_dir, exist_ok=True)

    with open(workflow_path, "w") as f:
        f.write(WORKFLOW_TEMPLATE)

    click.echo(f"Created {workflow_path}")
    click.echo()
    click.echo("Next steps — add these GitHub repository secrets:")
    click.echo("  NEXTSTAR_REGISTRY_URL  — your Nextstar registry API URL")
    click.echo("  NEXTSTAR_API_KEY       — your developer API key")
    click.echo()
    click.echo("Then push a tag (e.g. git tag v1.0.0 && git push --tags) to trigger the workflow.")
