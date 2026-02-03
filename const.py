"""Constants for the Enea integration."""
from typing import Final

DOMAIN: Final = "enea"

# URLs
URL_LOGIN: Final = "https://ebok.enea.pl/logowanie"
URL_INVOICE_HISTORY: Final = "https://ebok.enea.pl/invoices/invoice-history"
URL_CONSUMPTION_HISTORY: Final = "https://ebok.enea.pl/meter/consumptionHistory"

# Timeouts
REQUEST_TIMEOUT: Final = 30

# Date formats
ENEA_DATE_FORMAT: Final = "%d.%m.%Y"
ISO_DATE_FORMAT: Final = "%Y-%m-%d"

# Update interval in hours
UPDATE_INTERVAL_HOURS: Final = 12