"""Binary sensor platform for the Webasto Unite Modbus integration.

The charger reports the cable and the charging state as numeric codes,
which the sensor platform shows as text.  Automations and other
integrations need the same facts as on/off values, so this module
derives two binary sensors from registers the coordinator already
reads: whether a vehicle is plugged in and whether it draws energy.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CABLE_STATE, CHARGING_STATE, WebastoUniteCoordinator

# Cable state codes (register 1004) with a vehicle at the other end of the cable
CABLE_STATES_WITH_VEHICLE = (2, 3)
# Charging state code (register 1001) while the vehicle draws energy
CHARGING_STATE_CHARGING = 1


@dataclass(frozen=True, kw_only=True)
class WebastoUniteBinarySensorDescription(BinarySensorEntityDescription):
    """Describes a Webasto Unite binary sensor entity."""

    # Key of the register value in the coordinator data
    register_key: str
    # The codes this register is known to use
    known_codes: frozenset[int]
    # Turns a known register code into on or off
    is_on_fn: Callable[[Any], bool]


BINARY_SENSOR_DESCRIPTIONS: tuple[WebastoUniteBinarySensorDescription, ...] = (
    WebastoUniteBinarySensorDescription(
        key="vehicle_connected",
        name="Vehicle Connected",
        device_class=BinarySensorDeviceClass.PLUG,
        register_key="cable_state",
        known_codes=frozenset(CABLE_STATE),
        is_on_fn=lambda code: code in CABLE_STATES_WITH_VEHICLE,
    ),
    WebastoUniteBinarySensorDescription(
        key="vehicle_charging",
        name="Vehicle Charging",
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
        register_key="charging_state",
        known_codes=frozenset(CHARGING_STATE),
        is_on_fn=lambda code: code == CHARGING_STATE_CHARGING,
    ),
)


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the Webasto Unite binary sensors for a config entry."""
    coordinator: WebastoUniteCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        WebastoUniteBinarySensor(coordinator, description)
        for description in BINARY_SENSOR_DESCRIPTIONS
        if description.register_key in coordinator.data
    )


class WebastoUniteBinarySensor(
    CoordinatorEntity[WebastoUniteCoordinator], BinarySensorEntity
):
    """An on/off view of one state register of the charger."""

    entity_description: WebastoUniteBinarySensorDescription

    def __init__(
        self,
        coordinator: WebastoUniteCoordinator,
        description: WebastoUniteBinarySensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{description.key}"
        self._attr_name = description.name
        self._attr_device_info = coordinator.device_info

    @property
    def is_on(self) -> bool | None:
        """Return the state, or None while the charger gives no usable value.

        A register the charger refuses to read, or a code this integration
        has no meaning for, must show as unknown, not as off: "off" would
        tell a listener that the vehicle was unplugged.
        """
        code = self.coordinator.data.get(self.entity_description.register_key)
        if code not in self.entity_description.known_codes:
            return None
        return self.entity_description.is_on_fn(code)
