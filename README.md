# webasto_unite_modbus
Home Assistant integration for the Webasto Unite wallbox over Modbus TCP.

## On/off sensors

Two binary sensors show the charger state as on/off values, for automations
and for other integrations.

| Entity | On when | Register |
|---|---|---|
| Vehicle Connected | A vehicle is plugged in: cable state `Vehicle Connected` or `Vehicle Locked` | 1004 |
| Vehicle Charging | The vehicle draws energy: charging state `Charging` | 1001 |

A cable in the charger with no vehicle (`Cable Only`) counts as not connected.
The sensors show `unknown` when the charger refuses the register or sends a
code without a known meaning, and `unavailable` when the charger does not
answer. They never show `off` without a reading that says so.

## Use with an OCPP bridge

The [Webasto Unite OCPP Bridge](https://github.com/matkvaid/hass-webasto-ocpp-bridge)
reports charging sessions to an OCPP backend such as CircleLink. You choose the
charger there; the bridge then reads four sensors of this integration and
nothing else. It works with every version of this integration.

| The bridge reads | Sensor of this integration | Values |
|---|---|---|
| Car connected | Cable State | Vehicle Connected, Vehicle Locked, Cable Only, Disconnected |
| Charging | Charging State | Charging, Idle |
| Lifetime energy | Meter Reading | kWh |
| Charging power | Active Power Total | W |

Keep these four sensors enabled and leave Meter Reading in kWh, Wh or MWh.
The bridge follows a renamed sensor on its own.

Meter Reading is the charger's lifetime meter in steps of 0.1 kWh. The bridge
counts a session as the meter at unplug minus the meter at plug-in.

Charged Energy is the charger's own counter in steps of 0.001 kWh. On the one
charger it was watched on (firmware 3.187), it started again with each charge
of a plug-in. Use it for display, not for totals.
