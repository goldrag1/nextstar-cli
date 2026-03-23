"""Tests for nextstar_cli.register — developer registration."""

from unittest.mock import MagicMock, patch

import pytest
import requests


# ---------------------------------------------------------------------------
# Successful registration
# ---------------------------------------------------------------------------


@patch("nextstar_cli.register.requests.post")
def test_register_success(mock_post, capsys):
    """When registry returns 200, prints API key."""
    from nextstar_cli.register import run_register

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "message": {"api_key": "token dev123:secret456"}
    }
    mock_post.return_value = mock_response

    run_register(
        registry="https://registry.example.com",
        name="Test Dev",
        email="dev@example.com",
    )

    mock_post.assert_called_once()
    call_kwargs = mock_post.call_args
    assert "register_developer" in call_kwargs[0][0]
    body = call_kwargs[1]["json"]
    assert body["developer_name"] == "Test Dev"
    assert body["email"] == "dev@example.com"

    captured = capsys.readouterr()
    assert "Registration successful!" in captured.out
    assert "token dev123:secret456" in captured.out


# ---------------------------------------------------------------------------
# Registration fails (API error)
# ---------------------------------------------------------------------------


@patch("nextstar_cli.register.requests.post")
def test_register_api_error(mock_post, capsys):
    """When registry returns non-200, prints error and exits."""
    from nextstar_cli.register import run_register

    mock_response = MagicMock()
    mock_response.status_code = 409
    mock_response.json.return_value = {"exc_type": "DuplicateEntryError"}
    mock_response.text = "Conflict"
    mock_post.return_value = mock_response

    with pytest.raises(SystemExit) as exc_info:
        run_register(
            registry="https://registry.example.com",
            name="Test Dev",
            email="dev@example.com",
        )

    assert exc_info.value.code == 1
    captured = capsys.readouterr()
    assert "Registration failed" in captured.out


# ---------------------------------------------------------------------------
# Connection error
# ---------------------------------------------------------------------------


@patch("nextstar_cli.register.requests.post")
def test_register_connection_error(mock_post, capsys):
    """When registry is unreachable, prints error and exits."""
    from nextstar_cli.register import run_register

    mock_post.side_effect = requests.exceptions.ConnectionError("Connection refused")

    with pytest.raises(SystemExit) as exc_info:
        run_register(
            registry="https://registry.example.com",
            name="Test Dev",
            email="dev@example.com",
        )

    assert exc_info.value.code == 1
    captured = capsys.readouterr()
    assert "Could not connect" in captured.out
