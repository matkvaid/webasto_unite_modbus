"""Simulated Webasto Unite: a minimal Modbus TCP server for tests."""

import asyncio
import struct

SERIAL = "SN12345678"


def utf16_registers(text: str, count: int) -> list[int]:
    """One UTF-16 character per register, as the charger sends text."""
    return [ord(char) for char in text.ljust(count, "\x00")[:count]]


def ascii_registers(text: str, count: int) -> list[int]:
    """Two characters per register."""
    raw = text.encode().ljust(count * 2, b"\x00")[: count * 2]
    return [(raw[i] << 8) | raw[i + 1] for i in range(0, len(raw), 2)]


class FakeUnite:
    """Answer function codes 3, 4 and 6 from two register tables."""

    def __init__(self) -> None:
        """Fill the register tables with a charger at rest."""
        self.port = 0
        self.input: dict[int, int] = {}
        self.holding: dict[int, int] = {2000: 6, 2002: 60, 5004: 13, 6000: 0}
        self.writes: list[tuple[int, int]] = []
        self.fail_writes = False
        self.fail_read_addresses: set[int] = set()
        self.set_text(utf16_registers)
        self.input[290], self.input[291] = divmod(261211, 65536)  # YYMMDD
        self.input[401] = 22000
        self.input[404] = 1
        self.input[1002] = 1
        self.input[1036], self.input[1037] = divmod(12345, 65536)  # 1234.5 kWh
        self.input[1100] = 13
        self.input[1102] = 6
        self.input[1104] = 13
        self.input[1106] = 32
        for address in (1014, 1016, 1018):
            self.input[address] = 230
        self._writers: set[asyncio.StreamWriter] = set()
        self._server: asyncio.Server | None = None

    def set_text(self, encode) -> None:
        """Store the identification texts with the given encoding."""
        for address, text, count in (
            (100, SERIAL, 25),
            (130, "CP-1", 50),
            (190, "Webasto", 10),
            (210, "Unite", 5),
            (230, "v3.187.0", 50),
        ):
            for offset, value in enumerate(encode(text, count)):
                self.input[address + offset] = value

    async def _handle(self, reader, writer) -> None:
        self._writers.add(writer)
        try:
            while True:
                header = await reader.readexactly(7)
                tid, pid, length, uid = struct.unpack(">HHHB", header)
                pdu = await reader.readexactly(length - 1)
                body = self._answer(pdu)
                writer.write(struct.pack(">HHHB", tid, pid, len(body) + 1, uid) + body)
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            self._writers.discard(writer)
            writer.close()

    def _answer(self, pdu: bytes) -> bytes:
        function = pdu[0]
        if function in (3, 4):
            address, count = struct.unpack(">HH", pdu[1:5])
            if address in self.fail_read_addresses:
                return bytes([function | 0x80, 2])
            table = self.holding if function == 3 else self.input
            values = [table.get(address + i, 0) for i in range(count)]
            return bytes([function, count * 2]) + b"".join(
                struct.pack(">H", value) for value in values
            )
        if function == 6:
            address, value = struct.unpack(">HH", pdu[1:5])
            if self.fail_writes and address != 6000:
                return bytes([function | 0x80, 4])
            self.writes.append((address, value))
            self.holding[address] = value
            return pdu[:5]
        return bytes([function | 0x80, 1])

    async def start(self) -> None:
        """Listen on a free local port."""
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self.port = self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        """Close the server and all client connections."""
        self._server.close()
        for writer in list(self._writers):
            writer.close()
        await asyncio.sleep(0)
