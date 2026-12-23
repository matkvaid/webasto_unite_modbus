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
The sensors show `unknown` when the charger refuses the register and
`unavailable` when the charger does not answer. They never show `off`
without a reading.

## Use with an OCPP bridge

The [Webasto Unite OCPP Bridge](https://github.com/matkvaid/hass-webasto-ocpp-bridge)
reports charging sessions to an OCPP backend such as CircleLink. It reads four
values from this integration and finds them on its own.

| Bridge field | Entity of this integration | Unit |
|---|---|---|
| Car connected | Vehicle Connected | on/off |
| Charging | Vehicle Charging | on/off |
| Lifetime energy | Meter Reading | kWh |
| Charging power | Active Power Total | W |

Meter Reading is the charger's lifetime meter in steps of 0.1 kWh. The bridge
counts a session as the meter at unplug minus the meter at plug-in.

Charged Energy is the charger's own counter in steps of 0.001 kWh. On the
charger this was tested with (firmware 3.187), it starts again with each
charge and falls to zero at unplug. One plug-in with several charges then
shows only the last one. Use it for display, not for totals.
