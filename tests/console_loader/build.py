"""Build privately, using the same verified two-stage IPL3 as the probes."""
import json
import os
from pathlib import Path
import struct
import subprocess
from zlib import crc32
import sys

HERE = Path(__file__).resolve().parent
PROBES = HERE.parent / 'hw_probes'
sys.path.insert(0, str(PROBES))
import boot_image as hw


def verify_words(payload, elf, report=None):
    """Reject unresolved bootstrap references even with a valid ROM checksum."""
    symbols = subprocess.check_output(['mips-linux-gnu-nm', elf], text=True)
    addr = {name: int(value, 16) for value, _, name in
            (line.split() for line in symbols.splitlines() if len(line.split()) == 3)}
    base = 0x80000400
    start = addr['_source'] - base
    length = addr['_length']
    if not (0 < start < 0x7c00 and 0 < length < 0x8000 and
            start + length == len(payload) and addr['_begin'] == 0x80700000):
        raise ValueError('invalid resident layout')
    setup = struct.unpack_from('>17I', payload, addr['probe_main'] - base)
    if setup[:8] != (0x3c080080, 0x14c80010, 0, 0x3c088000,
                     0x25080000 | (start + 0x400), 0x3c09a070, 0x3c0a0000,
                     0x254a0000 | length) or setup[16] != 0x081c0000:
        raise ValueError('unexpected relocation instructions')
    resident = payload[start:]
    for words in ((0xbd150000, 0x0000000f, 0xbd100000),
                  (0x0c000100, 0), (0x3c04a070, 0x3c050000, 0x24a50000 | length)):
        if struct.pack(f'>{len(words)}I', *words) not in resident:
            raise ValueError(f'missing A1 machine words {words}')
    if 'capture_fault' in addr:
        offset = addr['capture_fault'] - addr['_begin']
        saves = [0x3c1a8071, 0xff400158]
        saves += [0xff400000 | n << 16 | (136 + n * 8) for n in range(32) if n != 26]
        saves += [0xd810, 0xff5b0188, 0xd812, 0xff5b0190]
        if struct.unpack_from(f'>{len(saves)}I', resident, offset) != tuple(saves):
            raise ValueError('incorrect 64-bit exception saves')
        for word in (0x42000018, 0x409b7000, 0x445bf800,
                     0x08000000 | (addr['capture_fault'] >> 2 & 0x3ffffff)):
            if word.to_bytes(4, 'big') not in resident:
                raise ValueError('missing exception instruction')
    if 'hang_fixture' in addr:
        pos = addr['hang_fixture'] - addr['_begin']
        if struct.unpack_from('>3I', resident, pos) != (0x8e480050, 0x3c091000, 0x3529ffff):
            raise ValueError('wrong branch-self fixture')
        if bytes.fromhex('40086000 00000000 ae480080') not in resident:
            raise ValueError('missing Status snapshot')
    if 'marker' in addr:
        pos = addr['marker'] - addr['_begin']
        setup = (0x3c188070, 0x27180000 | pos, 0x3c082000, 0x0308c025, 0x0c000100, 0, 15)
        if (resident[pos:pos + 4] != bytes.fromhex('13579bdf') or
                struct.pack('>7I', *setup) not in resident or
                bytes.fromhex('8e480054 3c09af00') not in resident):
            raise ValueError('wrong A5 overwrite fixture')
        if report is not None:
            report['damaged_crc32'] = crc32(resident[:pos] + bytes(4) + resident[pos + 4:])
    return crc32(resident)


def build(out, gate="a1"):
    if gate not in ("a1", "a2", "a3", "a5"):
        raise ValueError(gate)
    out.mkdir(parents=True, exist_ok=False)
    os.environ['TMPDIR'] = str(out)
    run = subprocess.check_call
    cross = 'mips-linux-gnu-'
    run([cross + 'gcc', '-march=vr4300', '-mtune=vr4300', '-mabi=32', '-EB',
         '-D' + gate.upper(), '-mfix4300', '-fno-pic', '-fno-pie', '-mno-abicalls', '-G0', '-nostdlib',
         '-no-pie', '-Wl,--build-id=none', '-T', HERE / 'a1.ld',
         PROBES / 'common/boot.S', HERE / 'a1.S', '-o', out / f'{gate}.elf'])
    run([cross + 'objcopy', '-O', 'binary', out / f'{gate}.elf', out / f'{gate}.bin'])
    with (out / f'{gate}.dis').open('w') as stream:
        run([cross + 'objdump', '-d', out / f'{gate}.elf'], stdout=stream)
    payload = (out / f'{gate}.bin').read_bytes()
    checks = {}
    code_crc = verify_words(payload, out / f'{gate}.elf', checks)
    ref = Path(os.environ["LIBDRAGON_ROM"]).absolute()
    license_path = ref.parent / "libdragon-LICENSE"
    source = hw.verify_libdragon_source(ref, license_path)
    staged = out / 'staged.bin'
    staged.write_bytes(source['stage2_prefix_bytes'] + hw.build_minimal_elf32(payload))
    rom = out / f'{gate}.z64'
    run([sys.executable, hw.MKZ64_PY, '--ipl3', ref, '--payload', staged,
         '--output', rom, '--title', 'RN64 ' + gate.upper()])
    report = hw.verify_built_rom(rom, payload, source)
    report['gate'] = gate
    report['resident_crc32'] = code_crc
    report.update(checks)
    (out / 'build.json').write_text(json.dumps(report, indent=2) + '\n')
    print(report)


if __name__ == '__main__':
    build(Path(sys.argv[1]).resolve(), *sys.argv[2:])
