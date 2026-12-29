"""Private child for the optional Mupen64Plus 2.6 interpreter check."""
import ctypes as c
import json
import os
from pathlib import Path
import struct
import sys

# Numeric constants from the installed public Mupen64Plus API.
ROM_OPEN, EXECUTE = 1, 5
RUN, BREAKPOINT, DEBUG_PC = 2, 1, 2
INT, BOOL, STRING = 1, 3, 4
BOOT, ENTRY, HALT = 0xA4000040, 0x80000400, 0x80000674


def finish(**result):
    # The debugger owns the emulation thread. Terminate this disposable child
    # at the breakpoint without resuming execution or calling into the core.
    print(json.dumps(result), flush=True)
    os._exit(0)


def check(value):
    if value:
        finish(status="api-error", code=value)


class Observer:
    def __init__(self, core, rom, detect, address):
        self.core, self.rom = core, rom
        self.detect, self.address = detect, address
        self.stages = []
        self.camera = False

    def message(self, context, level, text):
        if b"Using video capture backend: dummy" in text:
            self.camera = True
        if b"MTC0 instruction writing Index register" in text:
            finish(status="index-stop", pc=self.core.DebugGetState(DEBUG_PC) & 0xffffffff)
        if b"reserved opcode" in text:
            finish(status="opcode-stop", pc=self.core.DebugGetState(DEBUG_PC) & 0xffffffff)
        if b"R4300 emulator finished" in text:
            finish(status="early-stop")

    def initialize(self):
        if not self.camera:
            finish(status="capture-backend")
        for pc in (BOOT, ENTRY, HALT):
            if self.core.DebugBreakpointCommand(BREAKPOINT, pc, None) < 0:
                finish(status="breakpoint-error")
        check(self.core.DebugSetRunState(RUN))

    def word(self, addr):
        return self.core.DebugMemRead32(addr) & 0xffffffff

    def update(self, pc):
        self.stages.append(pc)
        if self.stages != [BOOT, ENTRY, HALT][:len(self.stages)]:
            finish(status="unexpected-pc", pc=pc)
        if pc == BOOT:
            for i in range(0, 64, 4):
                if self.word(BOOT-64+i):
                    finish(status="unexpected-header")
                self.core.DebugMemWrite32(BOOT-64+i, struct.unpack_from(">I", self.rom, i)[0])
        if pc == ENTRY:
            if self.word(self.detect) != 0x42800060:
                finish(status="transport-error")
            self.core.DebugMemWrite32(self.detect, 0)
            if self.word(self.detect):
                finish(status="transport-error")
        if pc == HALT:
            size = self.word(self.address+8)
            if not 56 <= size <= 5176 or (size-56) % 40:
                finish(status="missing-block")
            data = b"".join(struct.pack(">I", self.word(self.address+i)) for i in range(0,size,4))
            finish(status="block", data=data.hex())
        check(self.core.DebugSetRunState(RUN))
        check(self.core.DebugStep())


def execute(rom, detect, address):
    core = c.CDLL("libmupen64plus.so.2")
    observer = Observer(core, rom, detect, address)
    message = c.CFUNCTYPE(None,c.c_void_p,c.c_int,c.c_char_p)(observer.message)
    initialize = c.CFUNCTYPE(None)(observer.initialize)
    update = c.CFUNCTYPE(None,c.c_uint)(observer.update)
    vi = c.CFUNCTYPE(None)(lambda: None)
    check(core.CoreStartup(0x20106,b"/tmp",b"/usr/share/games/mupen64plus",None,message,None,None))
    section = c.c_void_p()
    check(core.ConfigOpenSection(b"Core",c.byref(section)))
    for key, kind, value in [(b"EnableDebugger",BOOL,1), (b"R4300Emulator",INT,0),
                             (b"DisableExtraMem",BOOL,0)]:
        check(core.ConfigSetParameter(section,key,kind,c.byref(c.c_int(value))))
    check(core.ConfigSetParameter(section,b"GbCameraVideoCaptureBackend1",STRING,b"dummy"))
    check(core.DebugSetCallbacks(initialize,update,vi))
    check(core.CoreDoCommand(ROM_OPEN,len(rom),rom))
    check(core.CoreDoCommand(EXECUTE,0,None))
    finish(status="early-stop")


if __name__ == "__main__":
    if sys.argv[1:] != ["--private-child"]:
        sys.exit("Use the parent driver with an isolated child.")
    detect, address, nonce = struct.unpack(">IIQ", sys.stdin.buffer.read(16))
    image = sys.stdin.buffer.read()
    rom = image.ljust(0x03f00fc0,b"\0") + nonce.to_bytes(8,"big") + bytes(56)
    execute(rom,detect,address)
