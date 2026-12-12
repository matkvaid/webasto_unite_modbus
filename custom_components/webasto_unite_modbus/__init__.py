"""The Webasto Unite Modbus integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN, PLATFORMS
from .coordinator import WebastoUniteCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Webasto Unite from a config entry."""
    coordinator = WebastoUniteCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    _async_migrate_device_identifier(hass, entry, coordinator)

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


@callback
def _async_migrate_device_identifier(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: WebastoUniteCoordinator
) -> None:
    """Give the existing device the correctly decoded serial number.

    Version 0.1.0 decoded the serial number with a NUL byte between the
    characters and registered the device under that text. Without this
    step the corrected serial number creates a second device and other
    integrations which refer to the existing device lose their entities.
    """
    serial_number = coordinator.data.get("serial_number")
    if not serial_number:
        return

    registry = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(registry, entry.entry_id)
    identifier = (DOMAIN, serial_number)
    if any(identifier in device.identifiers for device in devices):
        return

    for device in devices:
        if any(
            domain == DOMAIN
            and "\x00" in value
            and value.replace("\x00", "").strip() == serial_number
            for domain, value in device.identifiers
        ):
            registry.async_update_device(device.id, new_identifiers={identifier})
            return


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator: WebastoUniteCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.async_shutdown()

    return unload_ok
