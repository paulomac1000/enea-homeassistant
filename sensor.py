"""Sensor platform for Enea integration."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import EneaDataCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Enea sensors from a config entry."""
    coordinator: EneaDataCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[SensorEntity] = [
        EneaAccountSensor(coordinator, entry),
        EneaLatestInvoiceSensor(coordinator, entry),
        EneaConsumptionSensor(coordinator, entry),
    ]

    async_add_entities(entities)


class EneaBaseSensor(CoordinatorEntity[EneaDataCoordinator], SensorEntity):
    """Base class for Enea sensors."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: EneaDataCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._entry_id = entry.entry_id

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name=f"Enea ({self.coordinator.email})",
            manufacturer="Enea S.A.",
            model="e-BOK Account",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return (
            self.coordinator.last_update_success
            and self.coordinator.data is not None
        )


class EneaAccountSensor(EneaBaseSensor):
    """Sensor showing account balance (total to pay)."""

    _attr_translation_key = "account_balance"
    _attr_native_unit_of_measurement = "PLN"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:cash"

    def __init__(
        self,
        coordinator: EneaDataCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_account_balance"

    @property
    def native_value(self) -> float | None:
        """Return total amount to pay."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.total_to_pay

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional attributes."""
        if not self.coordinator.data:
            return {}

        data = self.coordinator.data

        attrs: dict[str, Any] = {
            "total_invoices": len(data.invoices),
            "unpaid_invoices": len(data.unpaid_invoices),
        }

        if data.unpaid_invoices:
            attrs["unpaid_invoice_numbers"] = [
                inv.number for inv in data.unpaid_invoices
            ]

        return attrs


class EneaLatestInvoiceSensor(EneaBaseSensor):
    """Sensor showing latest invoice details."""

    _attr_translation_key = "latest_invoice"
    _attr_native_unit_of_measurement = "PLN"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_icon = "mdi:receipt-text"

    def __init__(
        self,
        coordinator: EneaDataCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_latest_invoice"

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return (
            super().available
            and self.coordinator.data is not None
            and bool(self.coordinator.data.invoices)
        )

    @property
    def native_value(self) -> float | None:
        """Return the amount of latest invoice."""
        if not self.coordinator.data:
            return None

        invoice = self.coordinator.data.latest_invoice
        if not invoice:
            return None

        return invoice.amount

    @property
    def icon(self) -> str:
        """Return icon based on payment status."""
        if not self.coordinator.data:
            return "mdi:receipt-text"

        invoice = self.coordinator.data.latest_invoice
        if invoice and invoice.is_paid:
            return "mdi:receipt-text-check"
        return "mdi:receipt-text-clock"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional attributes."""
        if not self.coordinator.data:
            return {}

        invoice = self.coordinator.data.latest_invoice
        if not invoice:
            return {}

        attrs: dict[str, Any] = {
            "number": invoice.number,
            "date": invoice.date_iso,
            "type": invoice.invoice_type,
            "payment_date": invoice.payment_date_iso,
            "amount": invoice.amount,
            "amount_to_pay": invoice.amount_to_pay,
            "status": "paid" if invoice.is_paid else "unpaid",
            "currency": "PLN",
        }

        if invoice.paid_date_iso:
            attrs["paid_date"] = invoice.paid_date_iso

        return attrs


class EneaConsumptionSensor(EneaBaseSensor):
    """Sensor showing latest consumption reading."""

    _attr_translation_key = "energy_consumption"
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:lightning-bolt"

    def __init__(
        self,
        coordinator: EneaDataCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_consumption"

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return (
            super().available
            and self.coordinator.data is not None
            and bool(self.coordinator.data.consumption_readings)
        )

    @property
    def native_value(self) -> float | None:
        """Return the latest consumption value."""
        if not self.coordinator.data:
            return None

        reading = self.coordinator.data.latest_consumption
        if not reading:
            return None

        return reading.consumption

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional attributes."""
        if not self.coordinator.data:
            return {}

        reading = self.coordinator.data.latest_consumption
        if not reading:
            return {}

        attrs: dict[str, Any] = {
            "reading_date": reading.date_iso,
            "period_from": reading.period_from_iso,
            "period_to": reading.period_to_iso,
            "address": reading.address,
            "total_readings": len(self.coordinator.data.consumption_readings),
        }

        if reading.has_meter_number:
            attrs["meter_number"] = reading.meter_number

        return attrs