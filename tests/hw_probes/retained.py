"""Channel 0 INFO and READ for a neutral controller through four warm SI fixtures.

Nintendo SDK 5.2 rcp.h, lines 823–852, supplies the 64-byte DMA commands,
SI_STATUS bits and interrupt acknowledgement. Bit 3 retention across writes
of 0 or 8 is a hypothesis. No overlap is requested. The entry sample follows
common/boot.S and cannot establish the state before the physical boot stages.
"""

# Each sample is (SI_STATUS & 0x100b, MI_INTR & 2). At 1500 sample
# entry, after recorder init, after ACK 0 and after ACK 8. At 1505
# repeat ACK 8 and ACK 0. Between them observe DMA completion and ACK
# in each direction, then the reply header, payload, tail and guards.
IDLE = (0, 0)
DMA = (1 << 12, 2, *IDLE)
TAIL = (0, 0x1122, 0x3344)
INFO = (*DMA, *DMA, 0xff010300, 0x050002fe, 0, *TAIL)
READ = (*DMA, *DMA, 0xff010401, 0, 0xfe000000, *TAIL)
WORDS = {
    1500: (0x53495231, *(IDLE * 4)),
    1501: INFO, 1502: READ, 1503: INFO, 1504: READ,
    1505: IDLE * 2,
}
GROUP = (1500, 1501, [len(words) for words in WORDS.values()])
EXPECTED = {(cid, i): word for cid, words in WORDS.items() for i, word in enumerate(words)}
STATUS = {(1500, i) for i in (1, 3, 5, 7)} | {(1505, 0), (1505, 2)}
STATUS.update((cid, i) for cid in range(1501, 1505) for i in (0, 2, 4, 6))
ACCESSORY = {(1501, 9), (1503, 9)}


def predicted(cid, i, word, fixture):
    if fixture not in (None, "pak", "sticky", "both"):
        raise ValueError("unknown SI fixture")
    if fixture in ("pak", "both") and (cid, i) in ACCESSORY:
        return 0x050001fe
    if fixture in ("sticky", "both") and (cid, i) in STATUS:
        return word | 8
    return word
