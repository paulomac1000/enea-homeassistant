"""API client for Enea e-BOK portal."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime

import requests
from bs4 import BeautifulSoup, Tag

# Support both package (Home Assistant) and standalone (testing) imports
try:
    from .const import (
        ENEA_DATE_FORMAT,
        ISO_DATE_FORMAT,
        REQUEST_TIMEOUT,
        URL_CONSUMPTION_HISTORY,
        URL_INVOICE_HISTORY,
        URL_LOGIN,
    )
except ImportError:
    from const import (  # type: ignore[no-redef]
        ENEA_DATE_FORMAT,
        ISO_DATE_FORMAT,
        REQUEST_TIMEOUT,
        URL_CONSUMPTION_HISTORY,
        URL_INVOICE_HISTORY,
        URL_LOGIN,
    )

_LOGGER = logging.getLogger(__name__)


class EneaAuthError(Exception):
    """Exception raised when authentication fails."""


class EneaConnectionError(Exception):
    """Exception raised when connection fails."""


class EneaSessionExpiredError(EneaAuthError):
    """Exception raised when session has expired."""


def parse_float(value: str | None) -> float | None:
    """Extract float value from string like '364,42 zł' or '360 kWh'."""
    if not value:
        return None

    cleaned = value.strip().replace("\xa0", "").replace(" ", "")
    cleaned = cleaned.replace(",", ".")

    match = re.search(r"-?\d+\.?\d*", cleaned)
    if match:
        try:
            return float(match.group())
        except ValueError:
            pass

    return None


def parse_date(date_str: str | None) -> str | None:
    """Convert date from DD.MM.YYYY to ISO format."""
    if not date_str:
        return None

    date_str = date_str.strip()

    try:
        parsed = datetime.strptime(date_str, ENEA_DATE_FORMAT)
        return parsed.strftime(ISO_DATE_FORMAT)
    except ValueError:
        return None


def parse_date_for_sorting(date_str: str | None) -> datetime:
    """Parse date for sorting purposes."""
    if not date_str:
        return datetime.min

    try:
        return datetime.strptime(date_str.strip(), ENEA_DATE_FORMAT)
    except ValueError:
        return datetime.min


@dataclass
class Invoice:
    """Represents an invoice."""

    number: str
    date: str
    invoice_type: str
    payment_date: str
    amount: float | None
    amount_to_pay: float | None
    is_paid: bool
    paid_date: str | None = None

    @property
    def date_iso(self) -> str | None:
        """Return date in ISO format."""
        return parse_date(self.date)

    @property
    def payment_date_iso(self) -> str | None:
        """Return payment date in ISO format."""
        return parse_date(self.payment_date)

    @property
    def paid_date_iso(self) -> str | None:
        """Return paid date in ISO format."""
        return parse_date(self.paid_date)

    @property
    def safe_id(self) -> str:
        """Return safe ID for use in entity IDs."""
        return re.sub(r"[^a-zA-Z0-9]", "_", self.number)


@dataclass
class ConsumptionReading:
    """Represents a consumption reading."""

    date: str
    period_from: str
    period_to: str
    consumption: float | None
    address: str
    meter_number: str | None

    @property
    def date_iso(self) -> str | None:
        """Return date in ISO format."""
        return parse_date(self.date)

    @property
    def period_from_iso(self) -> str | None:
        """Return period_from in ISO format."""
        return parse_date(self.period_from)

    @property
    def period_to_iso(self) -> str | None:
        """Return period_to in ISO format."""
        return parse_date(self.period_to)

    @property
    def has_meter_number(self) -> bool:
        """Check if meter number is available."""
        return bool(self.meter_number and self.meter_number != "-")


@dataclass
class EneaData:
    """Container for all Enea data."""

    invoices: list[Invoice] = field(default_factory=list)
    consumption_readings: list[ConsumptionReading] = field(default_factory=list)

    @property
    def latest_invoice(self) -> Invoice | None:
        """Get the most recent invoice."""
        if not self.invoices:
            return None
        return max(self.invoices, key=lambda x: parse_date_for_sorting(x.date))

    @property
    def latest_consumption(self) -> ConsumptionReading | None:
        """Get the most recent consumption reading."""
        if not self.consumption_readings:
            return None
        return max(
            self.consumption_readings,
            key=lambda x: parse_date_for_sorting(x.date),
        )

    @property
    def unpaid_invoices(self) -> list[Invoice]:
        """Get list of unpaid invoices."""
        return [inv for inv in self.invoices if not inv.is_paid]

    @property
    def total_to_pay(self) -> float:
        """Get total amount to pay across all unpaid invoices."""
        return sum(
            inv.amount_to_pay or 0
            for inv in self.invoices
            if not inv.is_paid and inv.amount_to_pay
        )

    @property
    def has_data(self) -> bool:
        """Check if we have any data."""
        return bool(self.invoices or self.consumption_readings)


def _get_class_list(element: Tag) -> list[str]:
    """Get list of CSS classes from an element."""
    classes = element.get("class", [])
    if isinstance(classes, str):
        return classes.split()
    return list(classes)


def _find_column_exact(row: Tag, class_suffix: str) -> Tag | None:
    """Find column by exact class match (for invoice columns)."""
    target_class = f"datagrid-col-{class_suffix}"

    for div in row.find_all("div", class_="datagrid-col"):
        if target_class in _get_class_list(div):
            return div
    return None


def _find_column_contains(row: Tag, class_substring: str) -> Tag | None:
    """Find column where any class contains the substring (for dynamic suffixes)."""
    for div in row.find_all("div", class_="datagrid-col"):
        for css_class in _get_class_list(div):
            if class_substring in css_class:
                return div
    return None


def _find_column_by_class(row: Tag, class_name: str) -> Tag | None:
    """Find column by direct class name (no prefix)."""
    for div in row.find_all("div"):
        if class_name in _get_class_list(div):
            return div
    return None


class EneaApiClient:
    """Client for Enea e-BOK API."""

    def __init__(self, email: str, password: str) -> None:
        """Initialize the API client."""
        self._email = email
        self._password = password
        self._session: requests.Session | None = None

    def _get_session(self) -> requests.Session:
        """Get or create authenticated session."""
        if self._session is None:
            self._session = self._create_authenticated_session()
        return self._session

    def _invalidate_session(self) -> None:
        """Invalidate current session to force re-authentication."""
        if self._session:
            try:
                self._session.close()
            except Exception:  # noqa: BLE001
                pass
            self._session = None

    def _is_login_page(self, html: str) -> bool:
        """Check if the response is a login page (session expired)."""
        # Login page has these distinctive elements
        return (
            'name="token"' in html
            and 'name="btnSubmit"' in html
            and 'name="email"' in html
            and 'name="password"' in html
        )

    def _is_empty_data_page(self, html: str) -> bool:
        """Check if page has datagrid structure but no data rows."""
        soup = BeautifulSoup(html, "html.parser")
        datagrid = soup.find("div", class_="datagrid-body")
        if datagrid:
            rows = datagrid.find_all("div", class_="datagrid-row")
            return len(rows) == 0
        return False

    def _create_authenticated_session(self) -> requests.Session:
        """Create new authenticated session."""
        session = requests.Session()
        session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
        })

        try:
            response = session.get(URL_LOGIN, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
        except requests.exceptions.RequestException as err:
            raise EneaConnectionError(f"Failed to connect to Enea: {err}") from err

        soup = BeautifulSoup(response.text, "html.parser")
        token_input = soup.find("input", {"name": "token"})

        if not token_input or "value" not in token_input.attrs:
            raise EneaAuthError("CSRF token not found on login page")

        token = token_input["value"]

        login_data = {
            "email": self._email,
            "password": self._password,
            "token": token,
            "btnSubmit": "",
        }

        try:
            response = session.post(
                URL_LOGIN,
                data=login_data,
                allow_redirects=False,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.exceptions.RequestException as err:
            raise EneaConnectionError(f"Login request failed: {err}") from err

        if response.status_code == 200:
            soup = BeautifulSoup(response.text, "html.parser")
            error_div = soup.find("div", class_="alert-danger")
            if error_div:
                error_text = error_div.get_text(strip=True)
                raise EneaAuthError(f"Login failed: {error_text}")
            raise EneaAuthError("Login failed: invalid credentials")

        if response.status_code != 302:
            raise EneaAuthError(f"Unexpected response status: {response.status_code}")

        _LOGGER.debug("Successfully authenticated with Enea e-BOK")
        return session

    def validate_credentials(self) -> bool:
        """Validate credentials by attempting login."""
        self._invalidate_session()
        self._get_session()
        return True

    def _fetch_page(self, url: str, retry_on_auth_failure: bool = True) -> str:
        """Fetch a page with automatic re-authentication on session expiry."""
        session = self._get_session()

        try:
            response = session.get(url, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
        except requests.exceptions.RequestException as err:
            _LOGGER.error("Failed to fetch %s: %s", url, err)
            raise EneaConnectionError(f"Failed to fetch {url}: {err}") from err

        html = response.text

        # Check if we got redirected to login page (session expired)
        if self._is_login_page(html):
            if retry_on_auth_failure:
                _LOGGER.info("Session expired, re-authenticating...")
                self._invalidate_session()
                return self._fetch_page(url, retry_on_auth_failure=False)
            raise EneaSessionExpiredError("Session expired and re-authentication failed")

        return html

    def get_data(self) -> EneaData:
        """Fetch all data from Enea."""
        invoices = self._fetch_invoices()
        consumption = self._fetch_consumption()

        return EneaData(
            invoices=invoices,
            consumption_readings=consumption,
        )

    def _fetch_invoices(self) -> list[Invoice]:
        """Fetch invoice history."""
        try:
            html = self._fetch_page(URL_INVOICE_HISTORY)
        except EneaConnectionError as err:
            _LOGGER.error("Failed to fetch invoices: %s", err)
            return []

        return self._parse_invoices(html)

    def _fetch_consumption(self) -> list[ConsumptionReading]:
        """Fetch consumption history."""
        try:
            html = self._fetch_page(URL_CONSUMPTION_HISTORY)
        except EneaConnectionError as err:
            _LOGGER.error("Failed to fetch consumption: %s", err)
            return []

        return self._parse_consumption(html)

    def _parse_invoices(self, html: str) -> list[Invoice]:
        """Parse invoice history page."""
        soup = BeautifulSoup(html, "html.parser")
        datagrid = soup.find("div", class_="datagrid-body")

        if not datagrid:
            # Check if this might be a login page we missed
            if self._is_login_page(html):
                _LOGGER.warning("Received login page instead of invoice data")
            else:
                _LOGGER.debug(
                    "Invoice datagrid not found - account may have no invoice history"
                )
            return []

        invoices = []
        rows = datagrid.find_all("div", class_="datagrid-row")

        if not rows:
            _LOGGER.debug("No invoice rows found - invoice history is empty")
            return []

        for row in rows:
            invoice = self._parse_invoice_row(row)
            if invoice:
                invoices.append(invoice)

        _LOGGER.debug("Parsed %d invoices", len(invoices))
        return invoices

    def _parse_invoice_row(self, row: Tag) -> Invoice | None:
        """Parse a single invoice row."""
        try:
            # Use exact class matching to avoid 'payment' matching 'payment-date'
            date_col = _find_column_exact(row, "invoice-prognosis-date")
            name_col = _find_column_exact(row, "invoice-prognosis-name")
            payment_date_col = _find_column_exact(row, "invoice-prognosis-payment-date")
            value_col = _find_column_exact(row, "invoice-prognosis-value")
            payment_col = _find_column_exact(row, "invoice-prognosis-payment")
            status_col = _find_column_exact(row, "invoice-prognosis-status")

            if not all([
                date_col, name_col, payment_date_col,
                value_col, payment_col, status_col
            ]):
                return None

            date_span = date_col.find("span")
            date = date_span.text.strip() if date_span else ""

            number_span = name_col.find("span")
            type_div = name_col.find("div")

            if not number_span:
                return None

            number = number_span.text.strip()
            invoice_type = type_div.text.strip() if type_div else "Faktura"

            payment_date_span = payment_date_col.find("span")
            payment_date = (
                payment_date_span.text.strip() if payment_date_span else ""
            )

            value_span = value_col.find("span")
            amount = parse_float(value_span.text if value_span else None)

            payment_span = payment_col.find("span")
            amount_to_pay = parse_float(
                payment_span.text if payment_span else None
            )

            status_text = status_col.get_text(strip=True)
            is_paid = "Zapłacona" in status_text

            paid_date = None
            if is_paid:
                status_divs = status_col.find_all("div")
                for div in status_divs:
                    text = div.text.strip()
                    if re.match(r"\d{2}\.\d{2}\.\d{4}", text):
                        paid_date = text
                        break

            return Invoice(
                number=number,
                date=date,
                invoice_type=invoice_type,
                payment_date=payment_date,
                amount=amount,
                amount_to_pay=amount_to_pay,
                is_paid=is_paid,
                paid_date=paid_date,
            )

        except Exception as err:
            _LOGGER.debug("Failed to parse invoice row: %s", err)
            return None

    def _parse_consumption(self, html: str) -> list[ConsumptionReading]:
        """Parse consumption history page."""
        soup = BeautifulSoup(html, "html.parser")
        datagrid = soup.find("div", class_="datagrid-body")

        if not datagrid:
            if self._is_login_page(html):
                _LOGGER.warning("Received login page instead of consumption data")
            else:
                _LOGGER.debug(
                    "Consumption datagrid not found - "
                    "account may have no consumption history"
                )
            return []

        readings = []
        rows = datagrid.find_all("div", class_="datagrid-row")

        if not rows:
            _LOGGER.debug("No consumption rows found - consumption history is empty")
            return []

        for row in rows:
            reading = self._parse_consumption_row(row)
            if reading:
                readings.append(reading)

        _LOGGER.debug("Parsed %d consumption readings", len(readings))
        return readings

    def _parse_consumption_row(self, row: Tag) -> ConsumptionReading | None:
        """Parse a single consumption row."""
        try:
            # Exact match for standard columns
            date_col = _find_column_exact(row, "history-consumption-date")
            range_col = _find_column_exact(row, "history-consumption-range")
            counter_col = _find_column_exact(row, "history-consumption-counter")

            # Substring match for value column (has dynamic suffix like -0, -1)
            value_col = _find_column_contains(row, "history-consumption-value")

            # Direct class match for address (no datagrid-col- prefix, just "addres")
            address_col = _find_column_by_class(row, "addres")

            if not all([date_col, range_col, value_col, address_col]):
                return None

            date_span = date_col.find("span")
            date = date_span.text.strip() if date_span else ""

            range_span = range_col.find("span")
            range_text = range_span.text.strip() if range_span else ""

            period_from = ""
            period_to = ""
            if " - " in range_text:
                parts = range_text.split(" - ")
                period_from = parts[0].strip()
                period_to = parts[1].strip() if len(parts) > 1 else ""

            value_span = value_col.find("span")
            consumption = parse_float(value_span.text if value_span else None)

            address_span = address_col.find("span")
            address = address_span.text.strip() if address_span else ""

            meter_number = None
            if counter_col:
                counter_span = counter_col.find("span")
                if counter_span:
                    meter_text = counter_span.text.strip()
                    if meter_text and meter_text != "-":
                        meter_number = meter_text

            return ConsumptionReading(
                date=date,
                period_from=period_from,
                period_to=period_to,
                consumption=consumption,
                address=address,
                meter_number=meter_number,
            )

        except Exception as err:
            _LOGGER.debug("Failed to parse consumption row: %s", err)
            return None

    def close(self) -> None:
        """Close the session."""
        self._invalidate_session()