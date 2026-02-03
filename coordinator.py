"""Data coordinator for Enea integration."""
from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import (
    EneaApiClient,
    EneaAuthError,
    EneaConnectionError,
    EneaData,
)
from .const import DOMAIN, UPDATE_INTERVAL_HOURS

_LOGGER = logging.getLogger(__name__)


class EneaDataCoordinator(DataUpdateCoordinator[EneaData]):
    """Coordinator for fetching Enea data."""

    def __init__(
        self,
        hass: HomeAssistant,
        email: str,
        password: str,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=UPDATE_INTERVAL_HOURS),
        )
        self._client = EneaApiClient(email, password)
        self._email = email

    @property
    def email(self) -> str:
        """Return the email address."""
        return self._email

    async def _async_update_data(self) -> EneaData:
        """Fetch data from Enea."""
        try:
            data = await self.hass.async_add_executor_job(self._client.get_data)
        except EneaAuthError as err:
            self._client.close()
            raise UpdateFailed(f"Authentication failed: {err}") from err
        except EneaConnectionError as err:
            raise UpdateFailed(f"Connection failed: {err}") from err
        except Exception as err:
            _LOGGER.exception("Unexpected error fetching Enea data")
            raise UpdateFailed(f"Unexpected error: {err}") from err

        if not data.has_data:
            _LOGGER.debug(
                "No data received from Enea - account may have no active "
                "invoices or consumption history (e.g., switched provider)"
            )
            # Return empty data instead of failing - this is valid state
            # for accounts that switched providers
            return EneaData()

        _LOGGER.debug(
            "Fetched %d invoices and %d consumption readings",
            len(data.invoices),
            len(data.consumption_readings),
        )

        return data