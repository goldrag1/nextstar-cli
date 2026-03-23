"""Register a new developer account on the Nextstar registry."""

import click
import requests


def run_register(registry, name, email):
    """Register a new developer account on the registry."""
    url = f"{registry.rstrip('/')}/api/method/nextstar_registry.nextstar_registry.api.register_developer"

    try:
        resp = requests.post(url, json={
            "developer_name": name,
            "email": email,
        }, timeout=15)

        if resp.status_code == 200:
            data = resp.json().get("message", {})
            api_key = data.get("api_key", "")
            click.echo(click.style("Registration successful!", fg="green", bold=True))
            click.echo(f"  Email: {email}")
            click.echo(f"  API Key: {api_key}")
            click.echo("")
            click.echo("Save your API key — you'll need it for publishing.")
            click.echo("Set it as an environment variable:")
            click.echo(f'  export NEXTSTAR_API_KEY="{api_key}"')
        else:
            error = resp.json().get("exc_type", resp.text[:200])
            click.echo(click.style(f"Registration failed: {error}", fg="red"))
            raise SystemExit(1)
    except requests.exceptions.ConnectionError:
        click.echo(click.style(f"Could not connect to registry at {registry}", fg="red"))
        raise SystemExit(1)
