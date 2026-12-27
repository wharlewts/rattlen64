# Window 24 · RSP operand timing across BREAK

**The warm N64 kept both old operands through one intervening NOP.**
On the VSUM pair with adjacent LQVs and no gap, the first difference
was ACC_LO lane 0. RTL and default mode produced 0x0024, while pipeline
and the console gave 0x0009. With a one-NOP gap the console still gave
0x0009, where pipeline predicted 0x000C. Introducing a BREAK and
restarting at the first load preserved all 48 halfwords on each backend.

## Replay

Use GHDL mcode 5.0.1 and an external [N64_MiSTer checkout at
5725381](https://github.com/MiSTer-devel/N64_MiSTer/tree/5725381706e0710c1eb6d38b46f6675fc05a12ce).
The compiler checks seven SHA-256 pins. No vendor RTL is distributed here.

```sh
python3 -m unittest discover -s tools/external_suites
python3 tools/external_suites/rtl_rsp.py "$MISTER" > replay.log
python3 tools/external_suites/rsp_pair.py tasks --rtl "$MISTER" > pair.log
```

Use a fresh tasks directory. It contains big-endian IMEM and DMEM, hashes,
fixed seed 24, inputs and both per-lane predictions. Omitting --rtl generates
only the files. SHA-256 of replay.log was
`3b388e4339165f8fa42cca3643769df5536a7cc2b3244f2e3b340fde91713235`
before and after adding the paired bench. Two pair.log runs gave
`13a99e509b833db78f5372dd5f12e6a8777b19de9ae22f5485eba928fa13da77`.

## Reconciliation

[Window 17 T10](rsp17.md) issued 14 instructions per run. Its 72
conflicting pairs are the Cartesian product of functions 1C/1E/1F,
VD 1/2/3, layout 1/2, gap 0/1 and VMUDM off/on. The old continuous
RTL IDs use (hex function, gap, VD, multiply slot). Map layouts 1/2
to slots 6/11. All 72 default outcomes matched the 36 mapped results
across every lane. Both T10 multiply choices have the same prediction.
The no-multiply state was seeded in software only. Issue slots differ
between benches, and direct operands have no old RTL counterpart.

RTL matched immediate in 210/210 continuous schedules and delayed in
174/210. The separate 35/35 restart controls reload V0 and V1, alias
VD with V0 and seed low with nine. Their incoming state differs from
the continuous sweep. Neither sweep identifies a physical clock.

## Single-variable probes

The [task generator](../tools/external_suites/rsp_pair.py) writes 160
IMEM bytes and 192 DMEM bytes. Input V0 and V1 start at 1 and 8. VMUDM
at slot 8 seeds FFFF FFFE AFFD. Slot 11 changes from NOP to BREAK for
restart, with SP_PC reset to byte 48. Slots 12–13 load 4+i and 32+i.
Slot 14+gap issues the tested function. VSAR and SQV preserve V0, V1,
V2 and all three slices before final BREAK at slot 35. The six stores
go to initially poisoned DMEM offsets 96 through 191.

| IDs | Change from 2400 (1C, gap 0, VD=V0) | First low lane, immediate / delayed |
| --- | --- | --- |
| 2400–2401 | Continuous and restart | 36 / 9 |
| 2402–2404 | Repeat multiply at 10, completed DMA instead of CPU stores, or seed zero by changing the multiplicand | 36 / 9 |
| 2405–2406 | VD=V1 or V2 | 36 / 9 |
| 2407 | Gap 1 | 36 / 12 |
| 2408–2409 | 1E gap 1 VD=V1, 1F gap 0 VD=V2 | 36 / 12, 36 / 9 |
| 2410–2412 | No reload, gap 4, or multiply only | 36 / 36, 36 / 36, AFFD / AFFD |
| 2413–2416 | 3C, 3D, 3E, 3F | 36 / 36 for sums, AFFD / AFFD for VNULL |

In lane i=0..7 the two predictions differ only in low, with 36+2i
versus 9 (gap 0) or 12+i (gap 1). The seven negative controls agree
in both modes. Reserve unseen paired schedules for all seven functions
using restart, VD=V2, gap 1 and repeated multiply together. The old
sweeps are already observed and cannot serve as blind validation.

**RTL scope.** I_synthetic, no ROM or controller, 6 ns clock, maximum
50 edges for continuous and 80 for restart with eight inactive edges,
zero-initialized behavioral RAM, synchronous writes and async reads.
All 16 distinct paired core programs matched immediate. The core has
no loader DMA in this bench. Its read port sees completed inputs.

**Emulator scope.** Private loader, f43a54b, I_boot, NTSC 8 MiB,
no controller, 50 million step limit per boot. Cold and experimental
same-image warm re-entry after a separate primer were measured separately.
The loader checks the linked image bytes, waits for DMA idle, verifies
SP memory by full readback before launch and requires HALT and BROKE
before recording outputs. This tests completed loads only. Each reset
class independently yielded 17/17 immediate in default and 17/17
delayed in pipeline, including ten discriminators and seven controls.
The warm model retains RCP and RAM and approximates IPL3 re-entry.
Reject reset mismatches. Only the 12 runs with explicit matching
runner and reset class were used for the matrix.

| Private image | Cases | ROM SHA-256 |
| --- | --- | --- |
| paired | 2400–2407 | 672467b294637388a323b44d2b578b8e5b7e9c3dc57e611761118b9948b43d4a |
| spacing | 2408–2409 | 0a8f4ceb69d53e33250f040c163642b2e6cae4b0311d5a5267c724ee2d713e56 |
| controls | 2410–2416 | 387d6f14262afa686447b4ff06aba8bef54cae95977d9836972d2184d2e7ecfb |

## Reserved-vector regression

Replay run_external_suites.py with --suite peterlemon_extra --filter
RESERVED --workers 2 and then with --pipeline, keeping separate JSON
reports. The manifest SHA-256 was
`7d2e92c8a57277dafd8ae6c4a4d98e38e35518a54b2639f2a30462fba9ccdc7f`.
I_boot via rom_runner, NTSC 8 MiB, no controller, 20 million steps
per ROM. VACC changed from 0/8 to 8/8 and VSAC from 4/8 to 8/8.
V073, VEXTN, VEXTQ and VEXTT stayed at 4/8. Six others stayed at 8/8.
That leaves six default and four pipeline ROM failures. These guest
scores cannot resolve the operand disagreement.

| RSPCP2 suffix | ROM SHA-256 |
| --- | --- |
| V056 | e4c75efc72d8ceae5990a97383adde82985f349b6cd4089bc7023685db5c29ab |
| V073 | 228a3323a0b9d9ca5c97a3e57ecbe56753c73f3c25e461afd17eae704ecc273c |
| VACC | 67eebd8f353b454c191031cb14531bd55995d458cdb20a98db178d057e0f51bc |
| VADDB | 5dcd23ff624a93df127ba428b2c9400279529ef5ace07b520c66f5af4dfbd028 |
| VEXTN | e6f063fb980aed273dd71cc63dcfa01573e98313b92a040a385d05f602c03940 |
| VEXTQ | 16fafc6927d1ce9a71a2ab6d5536ec7d43fd2f878ce0860647f63d1855f6b924 |
| VEXTT | d1dd6494102c433e07536a574921de13717dd38d78756544ab42b0e66886730c |
| VMULQ | c01b3b146293859f2b8074d35856f877decb3a98b17fdd1eb976dd7d3b670256 |
| VRNDP | 086d0db259a352d7ec3fcb40e4cb25c1d95b869eda4921280acf3c3d46c6b7d6 |
| VSAC | 5b265ef51e77259c51b81189ef8f51789c5992a739b7e30d4988ed57b68ed457 |
| VSUBB | fc378a9e6006243f762cb86af532b966996f4a32e89feaada26e9c1ba96a495b |
| VSUT | a4c12703c3702bd6e87f37a1b6f25b8149bfd62a0500ddf00bc1dbb8b2269606 |

## Physical follow-up

One console, warm I_boot through direct IPL3 boot with 8 MiB, no
controller input. Three independent resets each of paired and spacing
completed with the ROM hashes above. Each attempt had a pre-run
manifest and a unique echoed nonce, increasing sequence, matching twin
captures, successful readback and completion checks. The host waited
three seconds. Each SP run was bounded by 196,608 status polls.
Each task ends at slot 35, including the intermediate BREAK for 2401.
No physical cold trials enter this comparison.

The three repetitions agreed in every recorded halfword. The console
returned nine in all eight low lanes of all ten tasks, including both
one-NOP cases. Default missed 10/10. Pipeline missed only 2407 and
2408. The first pipeline mismatch in paired was record 103 and in
spacing it was record 12. The other 40 halfwords per task agreed
across the console and both modes. Changing old operands is a necessary
control because the constant nine alone cannot identify its source.

The [sanitized warm observations](../tools/external_suites/rsp_warm.json)
encode six big-endian vectors per ID in V0, V1, V2, high, middle and low
order. The regression checks the two SP image hashes and compares
every halfword with immediate, two-slot and three-slot predictions.
Raw telemetry and ROMs stay private.

An isolated pipeline experiment retained one extra pre-LQV vector
through scalar issues and consecutive LQVs. It kept the original
history flush on BREAK, intervening vector instructions and other
vector loads. It reproduced all six warm captures in full-system
replay and still passed 8/12 reserved ROMs. Those ten tasks constrain
the minimum delay only. Test the upper boundary independently with

```sh
python3 tools/external_suites/rsp_pair.py edges --threshold --rtl "$MISTER"
```

The additional private threshold image has SHA-256
`3663f2f2a70217319a9faad7f5877a5749b1523497005c8d8c21bb9441d4f96e`.
IDs 2420–2422 vary VSUM spacing from two through four NOPs. 2423 and
2424 use functions 1E and 1F at gap two. 2425 shifts both loads and
consumer by one slot, 2426 reverses the loads, 2427 loads V0 alone
and 2428 seeds old values three and sixteen. The latter four preserve
the consumer distance from the first reload. In 2427 the missing
second load becomes a NOP. At gap two, three slots predict 12+i and
two slots predict 36+2i. All nine simulations matched immediate on
the core RTL.

### Held-out threshold results

The operator then repeated threshold three times under the same warm
protocol. The three-slot candidate and predictions were fixed before
these captures. The nine additional tasks matched the candidate across
all 48 halfwords on each repetition, including reversed reload order,
shifted issue slots and the single-load control. With the alternate
seed, low became 19 across all eight lanes. The two-NOP cases returned
12+i for each of 1C, 1E and 1F. Three and four NOPs returned 36+2i for
1C. Paired, spacing and threshold together gave 2/19 matches for
default, 10/19 for the old pipeline and 19/19 for three slots per
repetition. The nine independent boot comparisons matched all 741
records for the candidate including completion checks.

These observations constrain aligned LQV sequences for the three
tested functions. Other instructions, unaligned loads, physical cold
boots and the combined restart schedules reserved above remain
untested on silicon. The disagreement with the pinned RTL remains
open. Keep timing UNPINNED. No axiom or new proof is proposed.

### Pipeline change

Pipeline mode now keeps three prior issue slots for the existing
VSUM, V30 and V31 operand selection. The default path is unchanged.
T09 and T10 failed at the new boundary against the previous model,
then passed with the change. The historical T10 and RTL predictions
above still describe their original runs. The pinned quick system
test (SHA-256
`b2e4c04c46bf1ea230e91c17345893a1a588bdf6f0047d76bb8e132f812d8899`,
I_boot, NTSC 8 MiB, no controller) passed 6,395/6,395 at
1,188,371,343 of 2 billion pipeline steps on the isolated candidate.
The four unresolved reserved ROM failures remain. No guest expectations
were edited.
