# SI_DRAM_ADDR full-word holdout

The earlier [low-bit sweep](sibits.py) reported only bits 23–0. The
[implementation review](../../docs/validation/github-si-dp.md) describes
the alternative alignment rules. This test predicts **write AND
0x00fffffc** for every raw read. It introduces new addresses, a different
transition order and independent high-byte inputs.

| Cases | Inputs | Comparison |
|---|---|---|
| 2050 | SI and MI before and after acknowledgement | Require idle and record retained SI bit 3 separately |
| 2051, 2052 | Three-bit Gray order in lower RAM and reverse order in upper RAM with address bit 3 set | Check that bit 2 survives transitions and bits 1–0 clear |
| 2053 | Alternating banks across two 64 KiB boundaries | Check that changing the upper address does not change the low-bit rule |
| 2054, 2055 | Walking ones or zeros in bits 31–24, with 0xff and 0x00 controls at each physical address | Compare upper-byte zero against echoing the write |
| 2056 | Aligned marker 0x00275480 | Read twice and acknowledge SI |

Each address write is followed by an immediate read, an MI register
read, SYNC and a second address read. Both observed words are stored
in full. Cases 2051–2055 store ten pairs in indices 0–19, then masked
SI and MI status in 20–21. A busy sample aborts the test, leaving
2050.0 at 0xdeadbeef. Completion writes 0x53495731.

The [host scorer](siword.py) compares 102 raw address observations.
If the proposed mask holds, the previous byte-granular prediction
differs on 36 low-24-bit results and the eight-byte mask differs on 44.
The high byte is predicted zero on all 102 reads. The echo hypothesis
differs on the 36 reads following nonzero high-byte writes. The scorer
preserves the position and value of any nonzero high byte.

Use the [physical discovery procedure](README.md#physical-builds-and-offline-comparison)
on an 8 MiB console. The 24-bit address field stays within scratch RAM.
Bit 23 stays clear. The probe issues no SI DMA command and makes no
controller request. Address readback leaves transfer alignment unresolved.
