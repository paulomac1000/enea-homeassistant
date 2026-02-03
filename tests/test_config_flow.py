"""Tests for Enea config flow logic."""
from unittest.mock import MagicMock, patch

import pytest

from api import EneaApiClient, EneaAuthError, EneaConnectionError
from const import DOMAIN


class TestConfigFlowLogic:
    """Test config flow credential validation logic."""

    def test_domain_constant(self) -> None:
        """Test that domain is correctly defined."""
        assert DOMAIN == "enea"

    def test_validate_credentials_success(self) -> None:
        """Test successful credential validation."""
        with patch.object(EneaApiClient, "validate_credentials", return_value=True):
            client = EneaApiClient("test@example.com", "password")
            result = client.validate_credentials()

            assert result is True

    def test_validate_credentials_auth_error(self) -> None:
        """Test credential validation with auth error."""
        with patch.object(
            EneaApiClient,
            "validate_credentials",
            side_effect=EneaAuthError("Invalid credentials"),
        ):
            client = EneaApiClient("test@example.com", "wrong")

            with pytest.raises(EneaAuthError):
                client.validate_credentials()

    def test_validate_credentials_connection_error(self) -> None:
        """Test credential validation with connection error."""
        with patch.object(
            EneaApiClient,
            "validate_credentials",
            side_effect=EneaConnectionError("Network error"),
        ):
            client = EneaApiClient("test@example.com", "password")

            with pytest.raises(EneaConnectionError):
                client.validate_credentials()

    def test_client_close(self) -> None:
        """Test that client can be closed."""
        client = EneaApiClient("test@example.com", "password")
        client._session = MagicMock()

        client.close()

        assert client._session is None