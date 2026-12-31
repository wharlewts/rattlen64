# EEPROM write-in-progress discovery

## Problem

RattleN64 currently reports an EEPROM as ready immediately after a write. The hardware-informed [ares command handling](https://github.com/ares-emulator/ares/commit/48b8c8a3ffe8cef8943c2a6a1988d5cb1a3233a3) describes a busy INFO bit, reads returning `ff` while busy, and ignored writes receiving `80` while busy. A [follow-up change](https://github.com/ares-emulator/ares/commit/b35a639e33f1feee9203ad8415ada58fd8f88350) puts the observed interval at approximately 6 ms.

## Reproduce

```sh
make -C tests/hw_probes -f Makefile -f Makefile.eeprom-probe eeprom-images
python3 -B tests/hw_probes/eeprom.py \
  tools/nemu64_runner/target/release/nemu64_runner \
  tests/hw_probes/build/next_eeprom.z64
```

The runner uses a fresh temporary ROM and save backing for each capacity and execution mode. The guest issues EEPROM commands through SI DMA. It identifies the chip, reads block 127 as an alias control, writes pattern `11233547596b7d8f` to block 63, then immediately issues INFO, READ, and a competing WRITE with pattern `bd731942e86d95cf`. It samples INFO at bounded gaps up to 50 ms and reads blocks 63 and 127. Transport validation checks the nonce, record order, CRC, receive headers, chip identity and clean guest exit. The JSON preserves response bytes and Count ticks at transaction completion. Entries labeled `info_0ms` through `info_50ms` use minimum delays measured from completion of the first WRITE. The first three immediate follow-up commands execute before that sweep, so the first scheduled INFO samples can share similar times.

## Results

All four default/pipeline and 4/16 Kbit combinations confirmed the same protocol discrepancy. Immediate INFO returned ready, immediate READ returned the first pattern, and competing WRITE returned `00` and replaced the first pattern. Block 127 matched block 63 with 4 Kbit configured. With 16 Kbit configured, block 127 kept its original `ff` bytes. The silent ROM reproduced the same response bytes. [Replay receipt](../../docs/validation/eeprom-timing-replay.json)

## Repair acceptance

**Native timing qualification is blocked pending native 4 Kbit and 16 Kbit scratch fixtures.** The recorded runs identify the two emulated capacities. They do not establish whether a native chip was busy, when it became ready, or which bytes it returned during that interval.

Before booking repeat captures, qualify one physical pilot for each capacity.

1. Record the native chip or cartridge board identifier, capacity, boot image hash, and how the fixture routes guest EEPROM transactions to that chip. The SC64 emulated save profile is a separate compatibility fixture.
2. Use scratch media or verify a restorable backup before staging. **The probe overwrites block 63.** Package the physical image with the verified console boot path. The emulator build uses the probe IPL3 stub.
3. Record the chip ID and capacity alias control, the first write, the immediate INFO/READ/competing WRITE responses, the elapsed Count ticks through readiness, and the final readback. Require a complete capture with a busy sample followed by a ready sample before narrowing the interval. Preserve inconclusive trials together with the record of which responses were missing.

Promote the traced response bytes and measured busy interval to an oracle before changing emulator timing. Then verify that save identification and EEPROM read/write round trips still work.
