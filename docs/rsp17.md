# Window 17 RSP accumulator controls

The optional two-slot operand model changes only the low accumulator in
**72 of 630 paired schedules**. All 72 involve VSUM, V30 or V31 with two
LQVs and zero or one intervening NOP. Moving the multiply, replacing it
with a matching initial state or aliasing the destination with either
source never changed an accumulator result within a given schedule.
This is a prediction of the emulator. The timing remains **UNPINNED**.

## Reproduce

Run `make smoke SMOKE_TOOLS=tools/rsp_smoke`. The
[T10 test](../tools/rsp_smoke/src/reserved.rt) starts a fresh RSP for
each run. Its domain is `I_synthetic`, without a ROM, CPU, controller
or external input. Each run issues exactly 14 RSP instructions,
including BREAK. There is no proof or new axiom in this test.

The 1,260 runs cover seven functions, three choices of destination
(V1, V2 or V3), three layouts, five NOP gaps, two multiply choices
and two timing modes. The matrix includes repeated NOP controls.
Slots are numbered from zero. Unused slots contain scalar NOPs.

| Layout | VMUDM slot when enabled | LQV slots |
| --- | --- | --- |
| Direct operands | 8 − gap | none |
| Fixed multiply | 0 | 7 − gap, 8 − gap |
| Multiply just before loads | 6 − gap | 7 − gap, 8 − gap |

The gap ranges from 0 through 4. VMUDM multiplies −3 by 0x7001,
giving high, middle and low words `FFFF FFFE AFFD` in every lane.
The no-multiply control seeds this same value and the multiply
destination. In lane *i*, V1 and V2 start as 1 and 8 when using
loads. Both LQVs read aligned vectors from DMEM offsets 0 and 16.
Immediately before slot 9 every layout has V1 = 4 + *i* and
V2 = 32 + *i*. T10 checks these preconditions before proceeding.

Slot 9 issues the operation under test. Three VSAR instructions
read high, middle and low into V10, V11 and V12. T10 checks the
architectural accumulator, all VSAR outputs, both sources and the
independent destination after BREAK. For the six sum functions the
destination becomes zero. VNULL leaves the registers unchanged.

## Which sequences separate the hypotheses?

High and middle stayed `FFFF FFFE` throughout. The low words were
as follows, with decimal lane numbers 0–7.

| Function and schedule | Gap 0 | Gap 1 | Gaps 2–4 |
| --- | --- | --- | --- |
| Pipeline VSUM, V30, V31 with loads | 9 | 12 + *i* | 36 + 2 × *i* |
| Same three without loads or in default mode | 36 + 2 × *i* | 36 + 2 × *i* | 36 + 2 × *i* |
| VINST, VINSQ, VINSN in either mode | 36 + 2 × *i* | 36 + 2 × *i* | 36 + 2 × *i* |
| VNULL in either mode | 0xAFFD | 0xAFFD | 0xAFFD |

A useful console comparison would first omit VMUDM and vary the
gap after the pair of loads. A low value of 9 or 12 + *i* then cannot come from the
omitted multiply. Separately issue VMUDM without loads and compare
against the seeded control. A multiply-dependent change there could
indicate accumulator writeback. The
[upstream spacing comment](https://github.com/thelemmy/nemu64-test/blob/f53165dafa82e8fccf516527f797e8a7a9e4988d/src/tests/rsp/op_vector_arithmetic.rs#L798-L805)
motivates this distinction. No physical console was tested.

## Sequential software control

A separate diagnostic called [parallel-rsp](https://github.com/Themaister/parallel-rsp/tree/9ab776a2ce28899769c4f911403234cac62fc799)
helpers directly. For each function, destination, load choice and
multiply choice, it applied optional `RSP_VMUDM`, optional
`RSP_LQV` with offsets 0 and 1, then `RSP_RESERVED` or
`RSP_VNOP` for VNULL, and three `RSP_VSAR` calls with elements
8, 9 and 10. These 84 reference states omit NOPs and have no issue
timing. Comparing V1–V3 and V10–V12 in every lane gave 630/630
matching default schedules and 558/630 matching pipeline schedules.
All 576 differing lane records out of 10,080 differed only in V12.
The sequential helper cannot settle the timing question.

Seven isolated harness faults each failed T10. They injected a late
product, a corrupted aliased destination, cleared VNULL low, a lost
middle slice, a wrong high VSAR result, delayed VINSQ operands or
immediate V31 operands. The unchanged test passed again. These
were synthetic checks of the harness, separate from proof mutations.

The [reserved ROM results](../tools/diff_fuzz/rsp-reserved.md) remain
open for V073, VEXTN, VEXTQ and VEXTT in pipeline mode, 16 rows across
four images. Default mode additionally fails VACC and VSAC. No console
semantics or suite verdicts were changed by T10.
