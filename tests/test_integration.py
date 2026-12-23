"""Tests for the Webasto Unite Modbus integration against a simulated charger."""

import logging

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.webasto_unite_modbus.const import DOMAIN
from custom_components.webasto_unite_modbus.coordinator import decode_string

from .fake_unite import SERIAL, ascii_registers, utf16_registers

# The serial number as version 0.1.0 decoded it: a NUL byte between the characters
LEGACY_SERIAL = "\x00".join(SERIAL)


async def _setup(hass, unite) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"host": "127.0.0.1", "port": unite.port, "unit_id": 255, "scan_interval": 10},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _unload(hass, entry) -> None:
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def _state(hass, entry, platform, key):
    entity_id = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{entry.entry_id}_{key}"
    )
    return hass.states.get(entity_id)


@pytest.mark.parametrize(
    ("registers", "expected"),
    [
        (utf16_registers("Webasto", 10), "Webasto"),
        (ascii_registers("Webasto", 10), "Webasto"),
        ([value << 8 for value in utf16_registers("Webasto", 10)], "Webasto"),
        (utf16_registers("", 5), ""),
        (utf16_registers(" v3.187.0 ", 50), "v3.187.0"),
    ],
)
def test_decode_string(registers, expected):
    """Text is decoded without NUL bytes for every layout."""
    assert decode_string(registers) == expected


@pytest.mark.parametrize("encode", [utf16_registers, ascii_registers])
async def test_setup_reads_clean_text(hass, unite, encode):
    """Identification texts and the device contain no NUL bytes."""
    unite.set_text(encode)
    entry = await _setup(hass, unite)

    assert entry.state is ConfigEntryState.LOADED
    assert _state(hass, entry, "sensor", "serial_number").state == SERIAL
    assert _state(hass, entry, "sensor", "brand").state == "Webasto"
    assert _state(hass, entry, "sensor", "model").state == "Unite"
    assert _state(hass, entry, "sensor", "firmware_version").state == "v3.187.0"

    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert device.identifiers == {(DOMAIN, SERIAL)}
    assert device.name == "Webasto Unite"
    assert device.sw_version == "v3.187.0"
    await _unload(hass, entry)


async def test_existing_device_keeps_its_id(hass, unite):
    """The device created by version 0.1.0 is updated, not replaced."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"host": "127.0.0.1", "port": unite.port, "unit_id": 255, "scan_interval": 10},
    )
    entry.add_to_hass(hass)
    registry = dr.async_get(hass)
    legacy = registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, LEGACY_SERIAL)},
        name="\x00".join("Webasto") + " " + "\x00".join("Unite"),
    )

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    (device,) = dr.async_entries_for_config_entry(registry, entry.entry_id)
    assert device.id == legacy.id
    assert device.identifiers == {(DOMAIN, SERIAL)}
    assert device.name == "Webasto Unite"
    entities = er.async_entries_for_device(er.async_get(hass), legacy.id)
    assert len(entities) > 30
    await _unload(hass, entry)


async def test_unsupported_register_does_not_block_setup(hass, unite, caplog):
    """One register which the charger refuses leaves the other entities working."""
    unite.fail_read_addresses = {1512}
    entry = await _setup(hass, unite)

    assert entry.state is ConfigEntryState.LOADED
    assert _state(hass, entry, "sensor", "session_end_time").state == "unknown"
    assert _state(hass, entry, "sensor", "evse_max_current").state == "13.0"
    assert caplog.text.count("refused to read register 1512") == 1
    await _unload(hass, entry)


async def test_no_answer_for_any_register_fails_setup(hass, unite):
    """A charger which refuses every register is not set up."""
    unite.fail_read_addresses = set(range(7000))
    entry = await _setup(hass, unite)

    assert entry.state is ConfigEntryState.SETUP_RETRY
    await _unload(hass, entry)


async def test_energy_sensors(hass, unite, caplog):
    """Energy sensors use a state class which Home Assistant accepts."""
    caplog.set_level(logging.WARNING)
    entry = await _setup(hass, unite)

    meter = _state(hass, entry, "sensor", "meter_reading")
    assert meter.state == "1234.5"
    assert meter.attributes["state_class"] == "total_increasing"
    assert _state(hass, entry, "sensor", "charged_energy").attributes["state_class"] == (
        "total_increasing"
    )
    assert "impossible considering device class" not in caplog.text
    await _unload(hass, entry)


async def test_set_charging_current_limit(hass, unite):
    """The number entity writes register 5004 and shows the new value."""
    entry = await _setup(hass, unite)
    entity_id = _state(hass, entry, "number", "charging_current_limit").entity_id

    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": 10}, blocking=True
    )
    await hass.async_block_till_done()

    assert (5004, 10) in unite.writes
    assert hass.states.get(entity_id).state == "10.0"
    await _unload(hass, entry)


async def test_refused_write_raises_service_error(hass, unite):
    """A value which the charger refuses fails the service call with a clear error."""
    entry = await _setup(hass, unite)
    entity_id = _state(hass, entry, "number", "charging_current_limit").entity_id
    unite.fail_writes = True

    with pytest.raises(HomeAssistantError, match="refused value 10 for register 5004"):
        await hass.services.async_call(
            "number", "set_value", {"entity_id": entity_id, "value": 10}, blocking=True
        )
    assert hass.states.get(entity_id).state == "13.0"
    await _unload(hass, entry)


async def test_failsafe_timeout_has_unit(hass, unite):
    """The failsafe timeout is shown in seconds."""
    entry = await _setup(hass, unite)

    state = _state(hass, entry, "number", "failsafe_timeout")
    assert state.attributes["unit_of_measurement"] == "s"
    await _unload(hass, entry)


@pytest.mark.parametrize(
    ("cable_state", "charging_state", "connected", "charging"),
    [
        (0, 0, "off", "off"),  # no cable
        (1, 0, "off", "off"),  # cable without a vehicle
        (2, 0, "on", "off"),  # vehicle plugged in, not charging
        (3, 1, "on", "on"),  # vehicle locked and charging
    ],
)
async def test_vehicle_binary_sensors(
    hass, unite, cable_state, charging_state, connected, charging
):
    """The cable and charging codes are shown as on/off entities."""
    unite.input[1004] = cable_state
    unite.input[1001] = charging_state
    entry = await _setup(hass, unite)

    state = _state(hass, entry, "binary_sensor", "vehicle_connected")
    assert state.state == connected
    assert state.attributes["device_class"] == "plug"
    state = _state(hass, entry, "binary_sensor", "vehicle_charging")
    assert state.state == charging
    assert state.attributes["device_class"] == "battery_charging"
    await _unload(hass, entry)


async def test_vehicle_binary_sensors_follow_the_charger(hass, unite):
    """A new poll moves the binary sensors with the charger."""
    entry = await _setup(hass, unite)
    coordinator = hass.data[DOMAIN][entry.entry_id]
    assert _state(hass, entry, "binary_sensor", "vehicle_connected").state == "off"

    unite.input[1004] = 2
    unite.input[1001] = 1
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert _state(hass, entry, "binary_sensor", "vehicle_connected").state == "on"
    assert _state(hass, entry, "binary_sensor", "vehicle_charging").state == "on"
    await _unload(hass, entry)


async def test_refused_cable_register_is_unknown_not_off(hass, unite):
    """A register without a value must not look like an unplugged vehicle."""
    unite.input[1004] = 2
    unite.fail_read_addresses = {1004}
    entry = await _setup(hass, unite)

    assert _state(hass, entry, "binary_sensor", "vehicle_connected").state == "unknown"
    assert _state(hass, entry, "binary_sensor", "vehicle_charging").state == "off"
    await _unload(hass, entry)


async def test_code_without_a_meaning_is_unknown_not_off(hass, unite):
    """A code the charger's documentation does not name says nothing about the vehicle."""
    unite.input[1004] = 4
    unite.input[1001] = 7
    entry = await _setup(hass, unite)

    assert _state(hass, entry, "binary_sensor", "vehicle_connected").state == "unknown"
    assert _state(hass, entry, "binary_sensor", "vehicle_charging").state == "unknown"
    # The text sensors pass the code through as it is.
    assert _state(hass, entry, "sensor", "cable_state").state not in ("Cable Only", "Disconnected")
    await _unload(hass, entry)


async def test_lost_connection_makes_binary_sensors_unavailable(hass, unite):
    """While the charger does not answer, the state is unavailable, not off."""
    unite.input[1004] = 2
    entry = await _setup(hass, unite)
    coordinator = hass.data[DOMAIN][entry.entry_id]
    assert _state(hass, entry, "binary_sensor", "vehicle_connected").state == "on"

    unite.fail_read_addresses = set(range(7000))
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert _state(hass, entry, "binary_sensor", "vehicle_connected").state == "unavailable"
    await _unload(hass, entry)
