"""Manual-derived next_cpu expectations. No measured CPU latency oracle.

NEC VR4300, VR4305, VR4310 User's Manual U10504EJ7V0UM00, printed pages.
Source NEC_VR4300_Users_Manual_U10504EJ7V0UM.pdf, SHA-256
b7c1900f1707a4b238ebd82af1669e9628e4df4875ceabfa012a9d95b4716b75.

1140  §§5.4.2, 5.4.4 pp.147,150. Wired=31 forces both bounds to 31.
      This tests the singleton range, without assuming a decrement phase.
1141  §5.4.1 p.146. Index bit 5 survives register access.
1142  §5.4.3 pp.148–149, Table 5-7. Only defined mask values are written.
1143  §6.3.10 p.178. PErr has an eight-bit diagnostic field.
1144  §5.4.8 pp.154–155, Fig.5-18. Write reserved fields only as zero.
1145  §6.3.4 p.165. Compare retains all 32 bits.
1146  §§6.3.3–6, pp.164–171. Count wraps to Compare with IE/IM off.
      A zero in sample 1 means no IP7 observed within 4096 polls, not
      proof of a missing interrupt. Compare is then rewritten to clear IP7.
1147–8 §5.4.7 p.154 and Ch.16 pp.452,454,487,489. Uncontended cached
      word/doubleword pairs, SC success, data readback and LLAddr.
1149  §6.3.6 p.171. Cause.IP0 and IP1 can be set and cleared independently.
"""

WORDS = {
    1122: [0x43505531],
    1140: [31, 31, 31, 0],
    1141: [0, 31, 32, 63],
    1142: [((1 << (2 * i)) - 1) << 13 for i in range(7)],
    1143: [0, 0x55, 0xAA, 0xFF],
    1144: [(0xABCDE << 8) | (3 << 6), 0, 0],
    1145: [0x55555555, 0xAAAAAAAA, 0xFFFFFFFF, 0],
    1146: [0, 1 << 15, 0x400, 0],
    1147: [0x89ABCDEF, 1, 0x89ABCDEF + 1, 0x0024680C >> 4],
    1148: [0x12345678, 0xFFFFFFFF, 1, 0x12345679, 0, 0x00246818 >> 4],
    1149: [1 << 8, 1 << 9, 3 << 8, 0],
}
GROUP = (1122, 1140, [len(values) for values in WORDS.values()])
EXPECTED = {(cid, i): word for cid, words in WORDS.items() for i, word in enumerate(words)}
