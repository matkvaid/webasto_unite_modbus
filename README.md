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

An OCPP bridge such as
[hass-v2c-ocpp-bridge](https://github.com/sannylabs/hass-v2c-ocpp-bridge)
reads four values from Home Assistant. This integration provides all four.

| Bridge field | Entity of this integration | Unit |
|---|---|---|
| Car connected | Vehicle Connected | on/off |
| Charging | Vehicle Charging | on/off |
| Session energy | Charged Energy | kWh |
| Charge power | Active Power Total | W |

Charged Energy is the charger's session counter in steps of 0.001 kWh. It
falls to zero at unplug. Meter Reading is the charger's lifetime meter in
steps of 0.1 kWh.
