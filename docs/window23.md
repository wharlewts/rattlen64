# Window 23 · COP2 data selection

The aligned store in [Window 20](window20-warm.md) wrote 4. The
exception helper clears its diagnostic header with t0 and t1, then
loads t1 with 4. Register t1 is CPU register 9, also the rt field of
the SDC2 at 0x80000998. A CPU register source predicts a change if
we alter just t1. A shared transfer latch predicts the original
DMTC2 input. They give different predictions even with CU2 enabled,
no exception, identical destination and the same preload.

## Store controls

Each row had three warm console repetitions. Values are hexadecimal.
The pipeline column uses experimental warm IPL3 re-entry. The default
emulator raised RI for the ordinary SDC2 instructions, leaving the
sentinel intact. The ordinary SD/LD and no-store controls agreed on
both emulator paths.

| Case 310 unless indicated | Console result | Pipeline result |
|---|---|---|
| sdld, save source before the helper, SD then LD | fedcba9876543210 | fedcba9876543210 |
| sentinel, skip store | deadbeefcafebabe | deadbeefcafebabe |
| regvalue, set t1 in helper return delay slot | 51ab | fedcba9876543210 |
| priorzero, prioraddr, lateaddr, vary preceding LW into t3 | 4 | fedcba9876543210 |
| third, independent preload | 4 | 813524685acebdf0 |
| tzero, select register zero | 0 | fedcba9876543210 |
| twide, t2 retains preload | fedcba9876543210 | fedcba9876543210 |
| tthird, t2 retains third preload | 813524685acebdf0 | 813524685acebdf0 |
| tinvert, t2 holds bitwise inverse | 7ecadb97a531420f | 813524685acebdf0 |
| dsvalue, case 313 with t1 changed | ab51 | fedcba9876543210 |
| lwtwo, LWC2 into 9, store 10 | 0123456789abcdef | deadbeefcafebabe |

The aligned target was 0xa03fd000. The delay-slot control at
0x80000a64 preserved the branch and recovery PC. The syscall control
and checkpoint preceded each discovery. The original CU2-off and
misalignment controls remain in the previous matrix, including stale
BadVAddr outside the comparison mask.

### Same register after a load

With LWC2 from the sentinel and SDC2 to that address, both using
register 9, the low word was deadbeef each time. Pipeline produced
deadbeefcafebabe. The high words varied within a single ROM. The
second lwfirst run stopped the queue. Both copies of the telemetry
validated. A checkpoint recovery preceded the third repetition.

| Intervening instructions | High word 1 | High word 2 | High word 3 |
|---|---|---|---|
| One NOP, lwfirst | 814b8bb1 | db05c675 | f87de780 |
| None, lwnear | 4ffe0711 | 1bc1aa2a | 688766a7 |

Keep all six high words unresolved. They do not establish randomness
or architectural undefinedness.

## Register-only controls

Case 317 starts with DMTC2 t0,9 at 0x80000c24 and DMFC2 t1,9 at
0x80000c2c. Changing the read register to 10, initializing t1 to
51ab, omitting the transfer, shortening the first gap, moving the
first consumer earlier or changing the preload all returned
ffffffff80000f28 on the console. The no-preload control retains
whatever the prior boot and syscall left behind. On the emulator
the two modes returned zero without preload and the supplied pattern
otherwise. The source of the console value remains unresolved.

## Release decision

A trial replacing the pipeline SDC2 latch with GPR[rt] failed
pipeline smoke and exposed normal versus silent observer drift at
case 1005, index 6. The logged build produced 0000000000000015 and
the silent build ffffffff80003478 in this experiment. The T05
sequence contains LWC2 to 9, one NOP and SDC2 from 10. Its assembly
does not pin CPU register 10 immediately before the store. The
model change is excluded. Preserve the original tests and isolate
the preceding load and CPU register initialization in a separate pair.

Use the [Window 22 replay commands and bounds](window22.md#replay)
with the COP2 image directory and [Window 23 digest table](validation/window23.csv).
Every digest includes the four syscall records and four discovery
records. The high and low words appear separately in the last pair.
The tests establish bounded observations on the linked images. They
provide no general DMFC2 value or cold console prediction.

## Independent CPU readback

The sdafter control replaced SDC2 with ordinary SD t1, retaining
LWC2 and one NOP. Each low word was deadbeef. The high words were
faa0d8a7, c93d7b97 and 3c37bf83. Pipeline stored 4. Thus the preceding
load affects the value seen by an ordinary CPU store too. Upper-word
provenance remains unresolved. See the [three warm runs per layout](validation/window23-observations.csv).
The instruction column is the diagnostic recorder tag. In the
register-only layouts it retains the base DMTC2 tag even when the
transfer is omitted. Flags are the original packed diagnostic word.

For the separate T05 observer check, the unmodified logged console
returned fffffffff71448b9, ffffffff850fd243 and fffffffff3cd23f0.
The silent console returned ffffffff80003478 all three times. Replaying
the same six ROM and nonce combinations on the experimental warm
GPR build matched only the silent group. The logged group again
returned 0x15 each time. The hardware comparison tool rejected a direct
observer pair because the measured payload hashes differed. Treat the
two sets as separate observations. The boot histories differ between the
console and primer. Capture the last writer to t2 before the helper
and before the load to distinguish initial state from instrumentation.
