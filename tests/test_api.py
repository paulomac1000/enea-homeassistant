"""Tests for Enea API client."""
from unittest.mock import MagicMock, patch

import pytest
import requests

from api import (
    ConsumptionReading,
    EneaApiClient,
    EneaAuthError,
    EneaConnectionError,
    EneaData,
    Invoice,
    parse_float,
    parse_date,
)


class TestParseFloat:
    """Tests for parse_float function."""

    def test_simple_integer(self) -> None:
        assert parse_float("360") == 360.0

    def test_decimal_with_comma(self) -> None:
        assert parse_float("364,42") == 364.42

    def test_with_currency(self) -> None:
        assert parse_float("364,42 zł") == 364.42

    def test_with_nbsp(self) -> None:
        assert parse_float("364,42\xa0zł") == 364.42

    def test_with_unit(self) -> None:
        assert parse_float("360 kWh") == 360.0

    def test_negative(self) -> None:
        assert parse_float("-100,50 zł") == -100.50

    def test_zero(self) -> None:
        assert parse_float("0,00 zł") == 0.0

    def test_empty_string(self) -> None:
        assert parse_float("") is None

    def test_none(self) -> None:
        assert parse_float(None) is None

    def test_no_number(self) -> None:
        assert parse_float("abc") is None


class TestParseDate:
    """Tests for parse_date function."""

    def test_valid_date(self) -> None:
        assert parse_date("15.01.2025") == "2025-01-15"

    def test_with_whitespace(self) -> None:
        assert parse_date("  15.01.2025  ") == "2025-01-15"

    def test_invalid_date(self) -> None:
        assert parse_date("invalid") is None

    def test_empty_string(self) -> None:
        assert parse_date("") is None

    def test_none(self) -> None:
        assert parse_date(None) is None


class TestInvoice:
    """Tests for Invoice dataclass."""

    def test_date_iso(self, mock_invoice: Invoice) -> None:
        assert mock_invoice.date_iso == "2025-01-15"

    def test_payment_date_iso(self, mock_invoice: Invoice) -> None:
        assert mock_invoice.payment_date_iso == "2025-01-30"

    def test_paid_date_iso(self, mock_invoice: Invoice) -> None:
        assert mock_invoice.paid_date_iso == "2025-01-20"

    def test_safe_id(self, mock_invoice: Invoice) -> None:
        assert mock_invoice.safe_id == "P_24512342_0003_25"

    def test_is_paid_true(self, mock_invoice: Invoice) -> None:
        assert mock_invoice.is_paid is True

    def test_is_paid_false(self, mock_unpaid_invoice: Invoice) -> None:
        assert mock_unpaid_invoice.is_paid is False

    def test_unpaid_has_no_paid_date(self, mock_unpaid_invoice: Invoice) -> None:
        assert mock_unpaid_invoice.paid_date is None
        assert mock_unpaid_invoice.paid_date_iso is None


class TestConsumptionReading:
    """Tests for ConsumptionReading dataclass."""

    def test_date_iso(self, mock_consumption: ConsumptionReading) -> None:
        assert mock_consumption.date_iso == "2025-01-15"

    def test_period_from_iso(self, mock_consumption: ConsumptionReading) -> None:
        assert mock_consumption.period_from_iso == "2024-12-01"

    def test_period_to_iso(self, mock_consumption: ConsumptionReading) -> None:
        assert mock_consumption.period_to_iso == "2024-12-31"

    def test_has_meter_number_true(self, mock_consumption: ConsumptionReading) -> None:
        assert mock_consumption.has_meter_number is True

    def test_has_meter_number_false(
        self, mock_consumption_no_meter: ConsumptionReading
    ) -> None:
        assert mock_consumption_no_meter.has_meter_number is False

    def test_meter_number_value(self, mock_consumption: ConsumptionReading) -> None:
        assert mock_consumption.meter_number == "12345678"


class TestEneaData:
    """Tests for EneaData dataclass."""

    def test_latest_invoice(self, mock_enea_data: EneaData) -> None:
        latest = mock_enea_data.latest_invoice
        assert latest is not None
        assert latest.number == "P/24512342/0004/25"

    def test_latest_consumption(self, mock_enea_data: EneaData) -> None:
        latest = mock_enea_data.latest_consumption
        assert latest is not None
        assert latest.consumption == 360.0

    def test_total_to_pay(self, mock_enea_data: EneaData) -> None:
        assert mock_enea_data.total_to_pay == 250.50

    def test_unpaid_invoices(self, mock_enea_data: EneaData) -> None:
        unpaid = mock_enea_data.unpaid_invoices
        assert len(unpaid) == 1
        assert unpaid[0].number == "P/24512342/0004/25"

    def test_has_data_true(self, mock_enea_data: EneaData) -> None:
        assert mock_enea_data.has_data is True

    def test_has_data_false(self, mock_empty_data: EneaData) -> None:
        assert mock_empty_data.has_data is False

    def test_empty_data_defaults(self, mock_empty_data: EneaData) -> None:
        assert mock_empty_data.invoices == []
        assert mock_empty_data.consumption_readings == []
        assert mock_empty_data.latest_invoice is None
        assert mock_empty_data.latest_consumption is None
        assert mock_empty_data.total_to_pay == 0.0


class TestEneaApiClientParsing:
    """Tests for EneaApiClient parsing methods."""

    def test_parse_invoices(self, invoice_history_html: str) -> None:
        client = EneaApiClient("test@example.com", "password")
        invoices = client._parse_invoices(invoice_history_html)

        assert len(invoices) == 2

        assert invoices[0].number == "P/24512342/0003/25"
        assert invoices[0].date == "15.01.2025"
        assert invoices[0].invoice_type == "Faktura rzeczywista"
        assert invoices[0].amount == 364.42
        assert invoices[0].amount_to_pay == 0.0
        assert invoices[0].is_paid is True
        assert invoices[0].paid_date == "20.01.2025"

        assert invoices[1].number == "P/24512342/0002/24"
        assert invoices[1].is_paid is False

    def test_parse_consumption(self, consumption_history_html: str) -> None:
        client = EneaApiClient("test@example.com", "password")
        readings = client._parse_consumption(consumption_history_html)

        assert len(readings) == 2

        assert readings[0].date == "15.01.2025"
        assert readings[0].consumption == 360.0
        assert readings[0].meter_number == "12345678"
        assert readings[0].has_meter_number is True

        assert readings[1].meter_number is None
        assert readings[1].has_meter_number is False

    def test_parse_empty_datagrid(self, empty_datagrid_html: str) -> None:
        client = EneaApiClient("test@example.com", "password")
        invoices = client._parse_invoices(empty_datagrid_html)
        assert invoices == []


class TestEneaApiClientAuth:
    """Tests for EneaApiClient authentication."""

    def test_successful_login(self, login_page_html: str) -> None:
        with patch("api.requests.Session") as mock_session_class:
            mock_session = MagicMock()
            mock_session_class.return_value = mock_session

            mock_get_response = MagicMock()
            mock_get_response.text = login_page_html
            mock_get_response.raise_for_status = MagicMock()

            mock_post_response = MagicMock()
            mock_post_response.status_code = 302

            mock_session.get.return_value = mock_get_response
            mock_session.post.return_value = mock_post_response

            client = EneaApiClient("test@example.com", "password")
            result = client.validate_credentials()

            assert result is True

    def test_failed_login(self, login_page_html: str, login_error_html: str) -> None:
        with patch("api.requests.Session") as mock_session_class:
            mock_session = MagicMock()
            mock_session_class.return_value = mock_session

            mock_get_response = MagicMock()
            mock_get_response.text = login_page_html
            mock_get_response.raise_for_status = MagicMock()

            mock_post_response = MagicMock()
            mock_post_response.status_code = 200
            mock_post_response.text = login_error_html

            mock_session.get.return_value = mock_get_response
            mock_session.post.return_value = mock_post_response

            client = EneaApiClient("test@example.com", "wrong")

            with pytest.raises(EneaAuthError):
                client.validate_credentials()

    def test_connection_error(self) -> None:
        with patch("api.requests.Session") as mock_session_class:
            mock_session = MagicMock()
            mock_session_class.return_value = mock_session
            mock_session.get.side_effect = requests.exceptions.ConnectionError()

            client = EneaApiClient("test@example.com", "password")

            with pytest.raises(EneaConnectionError):
                client.validate_credentials()

    def test_missing_csrf_token(self) -> None:
        with patch("api.requests.Session") as mock_session_class:
            mock_session = MagicMock()
            mock_session_class.return_value = mock_session

            mock_get_response = MagicMock()
            mock_get_response.text = "<html><body>No token</body></html>"
            mock_get_response.raise_for_status = MagicMock()

            mock_session.get.return_value = mock_get_response

            client = EneaApiClient("test@example.com", "password")

            with pytest.raises(EneaAuthError):
                client.validate_credentials()

    def test_close_session(self) -> None:
        client = EneaApiClient("test@example.com", "password")
        mock_session = MagicMock()
        client._session = mock_session

        client.close()

        mock_session.close.assert_called_once()
        assert client._session is None

    def test_close_without_session(self) -> None:
        client = EneaApiClient("test@example.com", "password")
        client.close()
        assert client._session is None


class TestEneaApiClientGetData:
    """Tests for EneaApiClient.get_data method."""

    def test_get_data_success(
        self,
        login_page_html: str,
        invoice_history_html: str,
        consumption_history_html: str,
    ) -> None:
        with patch("api.requests.Session") as mock_session_class:
            mock_session = MagicMock()
            mock_session_class.return_value = mock_session

            mock_login_get = MagicMock()
            mock_login_get.text = login_page_html
            mock_login_get.raise_for_status = MagicMock()

            mock_login_post = MagicMock()
            mock_login_post.status_code = 302

            mock_invoice_response = MagicMock()
            mock_invoice_response.text = invoice_history_html
            mock_invoice_response.raise_for_status = MagicMock()

            mock_consumption_response = MagicMock()
            mock_consumption_response.text = consumption_history_html
            mock_consumption_response.raise_for_status = MagicMock()

            mock_session.get.side_effect = [
                mock_login_get,
                mock_invoice_response,
                mock_consumption_response,
            ]
            mock_session.post.return_value = mock_login_post

            client = EneaApiClient("test@example.com", "password")
            data = client.get_data()

            assert data.has_data is True
            assert len(data.invoices) == 2
            assert len(data.consumption_readings) == 2
            
class TestSessionExpiry:
    """Tests for session expiry handling."""

    def test_is_login_page_true(self) -> None:
        """Test detection of login page."""
        client = EneaApiClient("test@example.com", "password")
        login_html = """
        <form>
            <input name="token" value="123">
            <input name="email">
            <input name="password">
            <button name="btnSubmit">Login</button>
        </form>
        """
        assert client._is_login_page(login_html) is True

    def test_is_login_page_false(self) -> None:
        """Test that data page is not detected as login."""
        client = EneaApiClient("test@example.com", "password")
        data_html = """
        <div class="datagrid-body">
            <div class="datagrid-row">Data</div>
        </div>
        """
        assert client._is_login_page(data_html) is False

    def test_session_retry_on_expiry(
        self, login_page_html: str, invoice_history_html: str
    ) -> None:
        """Test that session is retried when expired."""
        with patch("api.requests.Session") as mock_session_class:
            mock_session = MagicMock()
            mock_session_class.return_value = mock_session

            # First call returns login page (session expired)
            # After re-auth, returns actual data
            mock_expired = MagicMock()
            mock_expired.text = login_page_html
            mock_expired.raise_for_status = MagicMock()

            mock_data = MagicMock()
            mock_data.text = invoice_history_html
            mock_data.raise_for_status = MagicMock()

            mock_login_post = MagicMock()
            mock_login_post.status_code = 302

            # Sequence: login page (initial auth), expired page, 
            # login page (re-auth), data page
            mock_session.get.side_effect = [
                mock_expired,  # Initial login page
                mock_expired,  # First data fetch - got login page (expired)
                mock_expired,  # Re-auth login page
                mock_data,     # Retry data fetch - success
            ]
            mock_session.post.return_value = mock_login_post

            client = EneaApiClient("test@example.com", "password")
            invoices = client._fetch_invoices()

            # Should have re-authenticated and returned data
            assert len(invoices) == 2