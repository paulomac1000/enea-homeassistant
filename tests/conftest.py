"""Pytest fixtures for Enea tests.

IMPORTANT: Mock homeassistant modules BEFORE any imports from the package.
This prevents ModuleNotFoundError when pytest tries to import __init__.py.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import Any
from unittest.mock import MagicMock

# =============================================================================
# MOCK HOMEASSISTANT MODULES - MUST BE FIRST!
# =============================================================================

# Create mock module hierarchy for homeassistant
# This must happen BEFORE any import from the enea package

def _create_mock_module(name: str) -> MagicMock:
    """Create a mock module and register it in sys.modules."""
    mock = MagicMock()
    mock.__name__ = name
    mock.__package__ = name.rsplit(".", 1)[0] if "." in name else name
    sys.modules[name] = mock
    return mock


# Core homeassistant modules
_create_mock_module("homeassistant")
_create_mock_module("homeassistant.core")
_create_mock_module("homeassistant.const")
_create_mock_module("homeassistant.config_entries")
_create_mock_module("homeassistant.exceptions")

# Helpers
_create_mock_module("homeassistant.helpers")
_create_mock_module("homeassistant.helpers.selector")
_create_mock_module("homeassistant.helpers.update_coordinator")
_create_mock_module("homeassistant.helpers.entity")
_create_mock_module("homeassistant.helpers.entity_platform")
_create_mock_module("homeassistant.helpers.device_registry")

# Components
_create_mock_module("homeassistant.components")
_create_mock_module("homeassistant.components.sensor")

# Set commonly used constants
sys.modules["homeassistant.const"].CONF_EMAIL = "email"
sys.modules["homeassistant.const"].CONF_PASSWORD = "password"
sys.modules["homeassistant.const"].UnitOfEnergy = MagicMock()
sys.modules["homeassistant.const"].Platform = MagicMock()
sys.modules["homeassistant.const"].Platform.SENSOR = "sensor"

# Set sensor constants
sys.modules["homeassistant.components.sensor"].SensorDeviceClass = MagicMock()
sys.modules["homeassistant.components.sensor"].SensorEntity = MagicMock
sys.modules["homeassistant.components.sensor"].SensorStateClass = MagicMock()

# Set device registry constants
sys.modules["homeassistant.helpers.device_registry"].DeviceEntryType = MagicMock()

# =============================================================================
# NOW WE CAN SAFELY IMPORT FROM THE PACKAGE
# =============================================================================

import pytest

# Add parent directory to path for imports
from pathlib import Path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Import the modules we actually want to test (api.py and const.py)
# These don't have HA dependencies (api.py has try/except fallback)
from api import (
    ConsumptionReading,
    EneaApiClient,
    EneaAuthError,
    EneaConnectionError,
    EneaData,
    Invoice,
)
from const import DOMAIN


# =============================================================================
# MOCK CLASSES FOR TESTS
# =============================================================================

@dataclass
class MockConfigEntry:
    """Mock ConfigEntry for testing."""

    entry_id: str = "test_entry_id"
    domain: str = "enea"
    title: str = "Enea (test@example.com)"
    data: dict = field(default_factory=lambda: {
        "email": "test@example.com",
        "password": "testpassword",
    })


class MockHass:
    """Mock Home Assistant instance for testing."""

    def __init__(self) -> None:
        self.data: dict[str, Any] = {}
        self.loop = None

    async def async_add_executor_job(self, func, *args):
        """Run sync function."""
        return func(*args)

    async def async_block_till_done(self):
        """Block until done."""
        pass


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture
def mock_invoice() -> Invoice:
    """Return mock invoice."""
    return Invoice(
        number="P/24512342/0003/25",
        date="15.01.2025",
        invoice_type="Faktura rzeczywista",
        payment_date="30.01.2025",
        amount=364.42,
        amount_to_pay=0.0,
        is_paid=True,
        paid_date="20.01.2025",
    )


@pytest.fixture
def mock_unpaid_invoice() -> Invoice:
    """Return mock unpaid invoice."""
    return Invoice(
        number="P/24512342/0004/25",
        date="15.02.2025",
        invoice_type="Faktura rzeczywista",
        payment_date="28.02.2025",
        amount=250.50,
        amount_to_pay=250.50,
        is_paid=False,
        paid_date=None,
    )


@pytest.fixture
def mock_consumption() -> ConsumptionReading:
    """Return mock consumption reading."""
    return ConsumptionReading(
        date="15.01.2025",
        period_from="01.12.2024",
        period_to="31.12.2024",
        consumption=360.0,
        address="MIASTO, UL. TESTOWA 1/2",
        meter_number="12345678",
    )


@pytest.fixture
def mock_consumption_no_meter() -> ConsumptionReading:
    """Return mock consumption reading without meter number."""
    return ConsumptionReading(
        date="15.01.2025",
        period_from="01.12.2024",
        period_to="31.12.2024",
        consumption=360.0,
        address="MIASTO, UL. TESTOWA 1/2",
        meter_number=None,
    )


@pytest.fixture
def mock_enea_data(
    mock_invoice: Invoice,
    mock_unpaid_invoice: Invoice,
    mock_consumption: ConsumptionReading,
) -> EneaData:
    """Return mock Enea data."""
    return EneaData(
        invoices=[mock_invoice, mock_unpaid_invoice],
        consumption_readings=[mock_consumption],
    )


@pytest.fixture
def mock_empty_data() -> EneaData:
    """Return empty Enea data."""
    return EneaData()


@pytest.fixture
def hass() -> MockHass:
    """Return mock Home Assistant instance."""
    return MockHass()


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return mock config entry."""
    return MockConfigEntry()


@pytest.fixture
def login_page_html() -> str:
    """Return mock login page HTML."""
    return """
    <!DOCTYPE html>
    <html>
    <body>
        <form action="/logowanie" method="post">
            <input type="hidden" name="token" value="csrf_token_123">
            <input type="email" name="email" class="form-control">
            <input type="password" name="password" class="form-control">
            <button type="submit" name="btnSubmit">Zaloguj</button>
        </form>
    </body>
    </html>
    """


@pytest.fixture
def login_error_html() -> str:
    """Return mock login error page HTML."""
    return """
    <!DOCTYPE html>
    <html>
    <body>
        <div class="alert alert-danger alert-dismissible fade show alert-form">
            <div>Wprowadzony adres e-mail lub hasło są nieprawidłowe.</div>
        </div>
        <form action="/logowanie" method="post">
            <input type="hidden" name="token" value="csrf_token_123">
        </form>
    </body>
    </html>
    """


@pytest.fixture
def invoice_history_html() -> str:
    """Return mock invoice history page HTML."""
    return """
    <!DOCTYPE html>
    <html>
    <body>
        <div class="datagrid-body">
            <div class="datagrid-row invoice-row">
                <div class="datagrid-row-content">
                    <div class="datagrid-col datagrid-col-invoice-prognosis-date">
                        <span>15.01.2025</span>
                    </div>
                    <div class="datagrid-col datagrid-col-invoice-prognosis-name">
                        <span class="font-semibold">P/24512342/0003/25</span>
                        <div>Faktura rzeczywista</div>
                    </div>
                    <div class="datagrid-col datagrid-col-invoice-prognosis-payment-date">
                        <span>30.01.2025</span>
                    </div>
                    <div class="datagrid-col datagrid-col-invoice-prognosis-value">
                        <span>364,42&nbsp;zł</span>
                    </div>
                    <div class="datagrid-col datagrid-col-invoice-prognosis-payment">
                        <span>0,00&nbsp;zł</span>
                    </div>
                    <div class="datagrid-col datagrid-col-invoice-prognosis-status">
                        <div>
                            <div>Zapłacona</div>
                            <div>20.01.2025</div>
                        </div>
                    </div>
                </div>
            </div>
            <div class="datagrid-row invoice-row">
                <div class="datagrid-row-content">
                    <div class="datagrid-col datagrid-col-invoice-prognosis-date">
                        <span>10.12.2024</span>
                    </div>
                    <div class="datagrid-col datagrid-col-invoice-prognosis-name">
                        <span class="font-semibold">P/24512342/0002/24</span>
                        <div>Faktura rzeczywista</div>
                    </div>
                    <div class="datagrid-col datagrid-col-invoice-prognosis-payment-date">
                        <span>24.12.2024</span>
                    </div>
                    <div class="datagrid-col datagrid-col-invoice-prognosis-value">
                        <span>250,50&nbsp;zł</span>
                    </div>
                    <div class="datagrid-col datagrid-col-invoice-prognosis-payment">
                        <span>250,50&nbsp;zł</span>
                    </div>
                    <div class="datagrid-col datagrid-col-invoice-prognosis-status">
                        <div>
                            <div>Nieopłacona</div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    """


@pytest.fixture
def consumption_history_html() -> str:
    """Return mock consumption history page HTML."""
    return """
    <!DOCTYPE html>
    <html>
    <body>
        <div class="datagrid-body">
            <div class="datagrid-row">
                <div class="datagrid-row-content">
                    <div class="datagrid-col datagrid-col-history-consumption-date">
                        <span>15.01.2025</span>
                    </div>
                    <div class="datagrid-col datagrid-col-history-consumption-range">
                        <span>01.12.2024 - 31.12.2024</span>
                    </div>
                    <div class="datagrid-col datagrid-col-history-consumption-value-0">
                        <span>360 kWh</span>
                    </div>
                    <div class="datagrid-col addres">
                        <span>MIASTO, UL. TESTOWA 1/2</span>
                    </div>
                    <div class="datagrid-col datagrid-col-history-consumption-counter">
                        <span>12345678</span>
                    </div>
                </div>
            </div>
            <div class="datagrid-row">
                <div class="datagrid-row-content">
                    <div class="datagrid-col datagrid-col-history-consumption-date">
                        <span>15.12.2024</span>
                    </div>
                    <div class="datagrid-col datagrid-col-history-consumption-range">
                        <span>01.11.2024 - 30.11.2024</span>
                    </div>
                    <div class="datagrid-col datagrid-col-history-consumption-value-0">
                        <span>729 kWh</span>
                    </div>
                    <div class="datagrid-col addres">
                        <span>MIASTO, UL. TESTOWA 1/2</span>
                    </div>
                    <div class="datagrid-col datagrid-col-history-consumption-counter">
                        <span>-</span>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    """


@pytest.fixture
def empty_datagrid_html() -> str:
    """Return mock page with empty datagrid."""
    return """
    <!DOCTYPE html>
    <html>
    <body>
        <div class="datagrid-body">
        </div>
    </body>
    </html>
    """