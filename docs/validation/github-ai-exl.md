# AI queue replacement and nested exceptions

These are source comparisons. The linked revisions supply predictions.
Only the cited console runs supply measurements.

## What changes when the AI queue is full?

Nintendo’s [SDK 5.2 register header](https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/header/rcp.htm)
defines two slots, address before length, an interrupt when FULL clears
and acknowledgement by writing AI_STATUS. [osAiSetNextBuffer](https://ultra64.ca/files/documentation/online-manuals/man-v5-2/allman52/n64man/os/osAiSetNextBuffer.htm)
reports failure on FULL. That API leaves a direct third register write
unspecified.

For three aligned, nonzero submissions M, A and B made before M drains,
the implementations predict different successors to M.

| Implementation | Pending length | Pending address |
|---|---|---|
| [ares writes](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/ai/io.cpp#L29-L45) and [promotion](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/ai/ai.cpp#L38-L56) | A | A |
| [MiSTer AI](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/AI.vhd#L175-L225) | A | A |
| [Gopher64 nonzero writes](https://github.com/gopher64/gopher64/blob/b8f9a70ad2183b376195e77ada582f18cca1844c/src/device/ai.rs#L154-L166) and [queue](https://github.com/gopher64/gopher64/blob/b8f9a70ad2183b376195e77ada582f18cca1844c/src/device/ai.rs#L90-L134) | B | B |
| [RattleN64 at 8cf236d](https://github.com/wharlewts/rattlen64/blob/8cf236d5a48dfd6adc1a52fe831d301e7b1bcd1d/crates/vi_ai/src/ai.rt#L289-L328) | B | A, provisional |

With interrupts enabled, all three external implementations signal a
start or promotion and generate no new interrupt on final drain.
[Gopher64 raises MI.AI when starting DMA](https://github.com/gopher64/gopher64/blob/b8f9a70ad2183b376195e77ada582f18cca1844c/src/device/ai.rs#L57-L74).
An uncleared earlier interrupt could hide the difference.

**Measured scope.** In the [warm controls](platform-followup.md#audio-controls),
1324 and 1326 tracked the last length class. After acknowledgement,
MI.AI stayed low at drain and after 4,096 status reads. The [capture
inventory](platform-followup.json) and [model inventory](platform-corrected.csv)
bound the comparison. Those tests left one address choice unresolved.

**Discriminator.** [next_tones](../../tests/hw_probes/tones.py) uses equal
lengths. Require the 500 Hz marker and separate 1 and 2 kHz controls in
1611–12. Classify the next two tones before revealing the order. For
1613–14, 1 then 2 kHz supports keeping the second address, 2 then 1 kHz
supports replacing it. Reject missing or ambiguous audio. Submitted pointers
cannot establish playback. A further control could write only a third
address, then repeat with only a third length. Avoid the
[8 KiB boundary workaround](https://github.com/DragonMinded/libdragon/blob/e356bf3f56f7afbf7e5246329562f145965cfdfc/src/audio.c#L244-L253).

## Where does a second TLB fault go?

The NEC VR4300 manual U10504EJ7V0UM00 conflicts with itself.
[Table 6-4](https://datasheets.chipdb.org/NEC/Vr-Series/Vr43xx/U10504EJ7V0UMJ1.pdf#page=181) and
[§6.4.8](https://datasheets.chipdb.org/NEC/Vr-Series/Vr43xx/U10504EJ7V0UMJ1.pdf#page=187) select the
general vector at offset `0x180` for a miss with EXL set.
[Figure 6-15](https://datasheets.chipdb.org/NEC/Vr-Series/Vr43xx/U10504EJ7V0UMJ1.pdf#page=203) labels
that path `0x080`, also used for XTLB refill.

[ares](https://github.com/ares-emulator/ares/blob/e4500a5579214f1236e09016e2267b181cdbb859/ares/n64/cpu/exceptions.cpp#L7-L29)
and [Gopher64](https://github.com/gopher64/gopher64/blob/b8f9a70ad2183b376195e77ada582f18cca1844c/src/device/exceptions.rs#L128-L189)
select `0x180` and preserve the original EPC and BD under EXL.
[MiSTer’s vector selector](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/cpu_cop0.vhd#L490-L514)
checks ERL there. Its [exception write path](https://github.com/MiSTer-devel/N64_MiSTer/blob/5725381706e0710c1eb6d38b46f6675fc05a12ce/rtl/cpu_cop0.vhd#L663-L671)
also warrants a nested test. These excerpts alone cannot establish the
behavior of the complete FPGA.

**Discriminator.** [next_nested](../../tests/hw_probes/nested.py) tags all
three vectors. Compare ordinary misses 1702–03 with 1707–08 inside a
SYSCALL handler. The opposite delay-slot placements distinguish preserved
EPC and BD from replacement. Require fresh ExcCode and BadVAddr. A stopped
ID ends the evidence for that run. Follow up with a mapped instruction
crossing a page boundary and a fault on the first fetch after ERET, as in
[n64-systemtest](https://github.com/lemmy-64/n64-systemtest/blob/196f5421173220eb2f63a7a99c64795dc0ea0698/src/tests/tlb/exceptions.rs#L385-L497).
Those exercise instruction fetch separately from a nested data load.
