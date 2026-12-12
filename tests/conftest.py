"""Fixtures for testing."""

import pytest

from .fake_unite import FakeUnite


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable custom integrations."""
    return


@pytest.fixture
def expected_lingering_timers():
    """Allow the reconnect timer of the Modbus client."""
    return True


@pytest.fixture
async def unite(socket_enabled):
    """Run a simulated Webasto Unite on a local TCP port."""
    charger = FakeUnite()
    await charger.start()
    yield charger
    await charger.stop()
