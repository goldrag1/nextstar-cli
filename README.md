# nextstar-cli

Developer CLI for the Nextstar App Store. Lint, publish, and manage Frappe apps on the Nextstar registry.

Standalone Python package with no Frappe dependency. Works in CI pipelines, local development, and GitHub Actions.

## Installation

```bash
pip install nextstar-cli
```

Requires Python 3.10 or later.

## Commands

### `nextstar lint`

Scan a Frappe app for security, privacy, and quality issues.

```bash
nextstar lint [APP_PATH] [--format text|json]
```

Checks for:

- **Critical** (blocks publish): `os.system()`, `os.popen()`, `eval()`, `exec()`, `subprocess` with `shell=True`, SQL injection patterns (`f-string` and `%s` formatting in `frappe.db.sql()`)
- **Warning**: `__import__()` dynamic imports
- **Info**: external HTTP requests via `requests`, `urllib`, `httpx`

Also extracts safety labels from `hooks.py`: DocTypes modified via `doc_events`, custom fields, scheduler jobs, and external API usage.

Exits with code 1 if any critical issues are found.

```
$ nextstar lint ./my_frappe_app

Found 2 issue(s):

  [CRITICAL] my_app/utils.py:42 — eval() call detected — allows arbitrary code execution
  [INFO] my_app/api.py:15 — External HTTP request detected — app makes outbound network calls

Safety Labels:
  DocTypes modified: Sales Invoice, Customer
  Custom fields:    3
  Scheduler jobs:   2
  External APIs:    yes

Summary: 1 critical, 0 warning, 1 info
```

JSON output for programmatic use:

```bash
nextstar lint ./my_frappe_app --format json
```

### `nextstar publish`

Lint and submit an app to the Nextstar registry.

```bash
nextstar publish [APP_PATH] --registry URL --api-key KEY --version VERSION
```

Steps performed:
1. Runs lint scan. Aborts if critical issues are found.
2. Extracts app metadata from `hooks.py` and git remote URL.
3. Posts submission to the registry API for AI scanning and approval.

Requires a git remote named `origin` on the app repository.

### `nextstar publish --archive`

Upload a `.tar.gz` archive for private distribution.

```bash
nextstar publish --archive my_app-1.0.0.tar.gz --version 1.0.0 [--price 49.99]
```

- Validates archive format and size (max 100MB)
- Uploads via multipart form to the registry
- Use `--price` for paid apps (default: 0, meaning free)

### `nextstar register`

Register as a developer on the Nextstar registry.

```bash
nextstar register --registry URL --name "Your Name" --email you@example.com
```

Returns an API key. Save it immediately -- it is shown only once.

```bash
export NEXTSTAR_API_KEY="your-api-key-here"
```

### `nextstar init-ci`

Scaffold a GitHub Actions workflow for automatic publishing on tag push.

```bash
nextstar init-ci [APP_PATH] [--registry URL] [--force]
```

Creates `.github/workflows/nextstar-publish.yml` with two jobs:

1. **lint** -- runs `nextstar lint` (must pass)
2. **publish** -- submits to the registry using the version from the git tag

Triggers on `v*` tags (e.g., `git tag v1.0.0 && git push --tags`).

Requires two GitHub repository secrets:
- `NEXTSTAR_REGISTRY_URL` -- registry API base URL
- `NEXTSTAR_API_KEY` -- developer API key

Use `--force` to overwrite an existing workflow file.

## Environment Variables

| Variable | Description |
|---|---|
| `NEXTSTAR_REGISTRY_URL` | Registry API base URL. Used by `publish`, `register`, and `init-ci`. |
| `NEXTSTAR_API_KEY` | Developer API key from `nextstar register`. Used by `publish`. |

All commands that accept `--registry` or `--api-key` flags also read from these environment variables as fallback.

## Integration with nextstar_apps_store

The lint patterns defined in this package (`SECURITY_PATTERNS`, `PRIVACY_PATTERNS` in `nextstar_cli.lint`) are the single source of truth for safety scanning. The `nextstar_apps_store` Frappe app imports these patterns for server-side scanning:

```python
from nextstar_cli.lint import SECURITY_PATTERNS, PRIVACY_PATTERNS
```

If `nextstar-cli` is not installed in the Frappe bench environment, the Frappe app falls back to a bundled copy of the patterns.

## Development

```bash
git clone <repo-url>
cd nextstar-cli
pip install -e ".[dev]"
pytest
```

## Dependencies

- [click](https://click.palletsprojects.com/) >= 8.0
- [requests](https://requests.readthedocs.io/) >= 2.28
- [pyyaml](https://pyyaml.org/) >= 6.0

## License

MIT
