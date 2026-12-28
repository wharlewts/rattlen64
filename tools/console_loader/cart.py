"""Single-owner SC64 USB transport. Open inside the lab lock, before reset.

Wire reference https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/docs/03_usb_interface.md
DTR handshake follows tools/n64lab_imported/sc64raw.py. A broken link cannot be
reused because a late CMP has no transaction identifier beyond the command byte.
"""
from collections import deque
from struct import pack, unpack
from time import monotonic, sleep

from . import job


class CartError(OSError):
    """Reopen the port and handshake again before further traffic."""


def _open_serial(port, timeout):
    import serial
    return serial.Serial(port, 115200, timeout=timeout,
                         write_timeout=timeout, exclusive=True)


class Cart:
    def __init__(self, port="/dev/ttyUSB0", timeout=5.0, *, reset_callback=None,
                 stream_factory=_open_serial):
        self.timeout = timeout
        self._device = port
        self._reset_callback = reset_callback
        self._stream_factory = stream_factory
        self._aux = deque()
        self.packets = deque()  # Non-AUX notifications, in arrival order.
        self._open()

    def _open(self):
        stream = self._stream_factory(self._device, self.timeout)
        self._port = stream
        try:
            stream.reset_output_buffer()
            self._dtr(True)
            stream.reset_input_buffer()
            self._dtr(False)
        except BaseException:
            self.close()
            raise

    def reset(self):
        """Start a new USB epoch before pulsing the console via reset.py.

        The owner supplies a no-argument callback that raises on failure.
        Verify deployer info independently at staging as in docs/window20-live.md.
        Leave the link open so the caller can receive the new HELLO.
        """
        if self._reset_callback is None:
            raise CartError("no reset callback installed")
        self.close()
        self._aux.clear()
        self.packets.clear()
        self._open()
        try:
            # Match tools/hw_diff/sc64_stage.py. Firmware returns the mask
            # (1 << 2), whereas a normalized boolean reads as 1.
            # https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/sw/controller/src/fpga.h#L103
            if self.config_get(1) not in (1, 4):
                raise CartError("ROM writes disabled before reset")
            self._reset_callback()
        except BaseException:
            self.close()
            raise

    def _dtr(self, state):
        self._port.dtr = state
        deadline = monotonic() + self.timeout
        while self._port.dsr != state:
            if monotonic() >= deadline:
                raise CartError(f"SC64 did not acknowledge DTR={state}")
            sleep(0.005)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        if self._port is not None:
            port, self._port = self._port, None
            port.close()

    def _read(self, count, deadline, idle=False):
        data = bytearray()
        while len(data) < count:
            remaining = deadline - monotonic()
            if remaining > 0:
                self._port.timeout = remaining
                part = self._port.read(count - len(data))
                if part:
                    data.extend(part)
                    continue
            if idle and not data:
                return None
            raise CartError("SC64 timeout or truncated frame")
        return bytes(data)

    def _receive(self, deadline, command=None, expected=0):
        """Queue PKT frames even before CMP. Idle AUX waits send no commands."""
        while True:
            header = self._read(8, deadline, idle=command is None)
            if header is None:
                return None
            token, ident, size = unpack(">3scI", header)
            if token == b"PKT":
                if len(self._aux) + len(self.packets) >= 256:
                    raise CartError("SC64 async queue full")
                if ident == b"X":
                    if size != 4:
                        raise CartError("bad AUX_DATA length")
                    self._aux.append(int.from_bytes(self._read(4, deadline), "big"))
                    if command is None:
                        return self._aux.popleft()
                elif size <= 65536:
                    self.packets.append((ident, self._read(size, deadline)))
                else:
                    raise CartError("oversize async packet")
            elif token == b"CMP" and ident == command and size == expected:
                return self._read(size, deadline)
            else:
                raise CartError(f"unexpected SC64 response {header!r}")

    def _exchange(self, request=None, expected=0, timeout=None):
        if self._port is None:
            raise CartError("closed SC64 link")
        deadline = monotonic() + (self.timeout if timeout is None else timeout)
        try:
            if request is None:
                if self._aux:
                    return self._aux.popleft()
                return self._receive(deadline)
            if self._port.write(request) != len(request):
                raise CartError("short SC64 command write")
            return self._receive(deadline, request[3:4], expected)
        except BaseException:
            self.close()
            raise

    def config_get(self, ident):
        data = self._exchange(pack(">4sII", b"CMDc", ident, 0), 4)
        return int.from_bytes(data, "big")

    def mem_read(self, address, length):
        if not (0 <= length <= 0x400000 and 0 <= address <= 0x4000000 - length):
            raise ValueError("read outside SDRAM or over 4 MiB")
        if length == 0:
            return b""
        return self._exchange(pack(">4sII", b"CMDm", address, length), length)

    def mem_write(self, address, data):
        data = bytes(data)
        regions = ((job.DESC, job.STATUS), (job.PAYLOAD, job.PAYLOAD + job.MAX_PAYLOAD),
                   (job.INPUTS, job.RESULTS))
        if not any(lo <= address and address + len(data) <= hi for lo, hi in regions):
            raise ValueError("write outside host-owned loader mailboxes")
        if data:
            self._exchange(pack(">4sII", b"CMDM", address, len(data)) + data)

    def aux_write(self, word):
        if word >> 24 != job.RUN:
            raise ValueError("only RUN is allowed")
        self._exchange(pack(">4sII", b"CMDX", word, 0))

    def recv_aux(self, timeout):
        """Return a queued AUX word or wait up to timeout seconds. None on idle."""
        return self._exchange(timeout=timeout)
