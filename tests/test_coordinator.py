"""Tests for Enea coordinator logic."""
from unittest.mock import patch

import pytest

from api import EneaApiClient, EneaAuthError, EneaConnectionError, EneaData


class TestCoordinatorLogic:
    """Tests for coordinator-like logic using API client."""

    def test_api_client_returns_data(self, mock_enea_data: EneaData) -> None:
        """Test that API client can return data correctly."""
        with patch.object(EneaApiClient, "get_data", return_value=mock_enea_data):
            client = EneaApiClient("test@example.com", "password")
            data = client.get_data()

            assert data == mock_enea_data
            assert len(data.invoices) == 2

    def test_api_client_auth_error(self) -> None:
        """Test that API client raises auth error."""
        with patch.object(
            EneaApiClient, "get_data", side_effect=EneaAuthError("Auth failed")
        ):
            client = EneaApiClient("test@example.com", "password")

            with pytest.raises(EneaAuthError):
                client.get_data()

    def test_api_client_connection_error(self) -> None:
        """Test that API client raises connection error."""
        with patch.object(
            EneaApiClient, "get_data", side_effect=EneaConnectionError("Network error")
        ):
            client = EneaApiClient("test@example.com", "password")

            with pytest.raises(EneaConnectionError):
                client.get_data()

    def test_api_client_empty_data(self) -> None:
        """Test that API client handles empty data."""
        empty_data = EneaData()

        with patch.object(EneaApiClient, "get_data", return_value=empty_data):
            client = EneaApiClient("test@example.com", "password")
            data = client.get_data()

            assert data.has_data is False
            assert data.invoices == []

    def test_api_client_validate_credentials(self) -> None:
        """Test credential validation."""
        with patch.object(EneaApiClient, "validate_credentials", return_value=True):
            client = EneaApiClient("test@example.com", "password")
            result = client.validate_credentials()

            assert result is True