import click


@click.group()
@click.version_option(version="0.1.0")
def main():
    """Nextstar CLI — lint and publish Frappe apps."""
    pass


@main.command()
@click.argument("app_path", default=".")
@click.option("--format", "output_format", type=click.Choice(["text", "json"]), default="text")
def lint(app_path, output_format):
    """Scan a Frappe app for security, privacy, and quality issues."""
    from nextstar_cli.lint import run_lint

    run_lint(app_path, output_format)


@main.command()
@click.argument("app_path", default=".")
@click.option("--registry", envvar="NEXTSTAR_REGISTRY_URL", required=True, help="Registry API URL")
@click.option("--api-key", envvar="NEXTSTAR_API_KEY", required=True, help="Developer API key")
@click.option("--version", "app_version", required=True, help="Version to publish")
@click.option("--archive", type=click.Path(exists=True), help="Upload .tar.gz archive for private distribution")
@click.option("--price", type=float, default=0, help="Price for paid app (0 = free)")
def publish(app_path, registry, api_key, app_version, archive, price):
    """Lint, generate safety labels, and submit app to the Nextstar registry."""
    if archive:
        from nextstar_cli.publish import run_publish_archive

        run_publish_archive(archive, registry, api_key, app_version, price)
    else:
        from nextstar_cli.publish import run_publish

        run_publish(app_path, registry, api_key, app_version)


@main.command("init-ci")
@click.argument("app_path", default=".")
@click.option("--registry", envvar="NEXTSTAR_REGISTRY_URL", help="Registry API URL")
@click.option("--force", is_flag=True, help="Overwrite existing workflow")
def init_ci(app_path, registry, force):
    """Scaffold GitHub Actions workflow for auto-publish on tag."""
    from nextstar_cli.init_ci import run_init_ci

    run_init_ci(app_path, registry, force)


@main.command()
@click.option("--registry", envvar="NEXTSTAR_REGISTRY_URL", required=True, help="Registry API URL")
@click.option("--name", required=True, help="Your name")
@click.option("--email", required=True, help="Your email")
def register(registry, name, email):
    """Register as a developer on the Nextstar registry."""
    from nextstar_cli.register import run_register

    run_register(registry, name, email)


if __name__ == "__main__":
    main()
