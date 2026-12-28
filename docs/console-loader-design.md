# Console loader: run tests on the N64 without building a ROM each time

**Hardware progress on 2026-12-27 (Chicago)**

One 8 MiB N64 with a SummerCart64 v2.20.2 in direct ROM mode passed A1 through A5.
All runs used warm resets (`I_boot`), no controller input and the recorded lab wiring and firmware.
These observations assume correct host telemetry and reset signaling. No additional axioms or formal proofs are claimed.
Each row has zero unresolved cases within its stated scope.

| Gate | Observed scope | ROM SHA-256 |
|---|---|---|
| A1 | k=1,000 consecutive return-only jobs with matching nonces, sequence numbers and CRCs | `85288ac6b245b52f3569234a2d1a8dab6f30e65bdd89d5d01335829c55d5866d` |
| A2 | k=1 job per boot, three fault and recovery pairs covering address error, reserved instruction and TLB load miss | `b1ad3a93f17de2fd07d8ae7ee630dc5622096042e123b1933c675dc4ce4330be` |
| A3 and A4 | k=1 job per boot, one intentional hang followed by automatic reset and a successful job. All 2,048 black-box bytes survived | `bf12fa3d44bf575d89cb5336dfb9b69fc64677c65ab55a217ac593c133161455` |
| A5 | k=1 job per boot, one controlled word overwrite with the detector intact. The loader rejected the result and recovered after reset | `a40bb83b85f132338209f87d9338f9dcec7faa03d336e0aaace0c2990b8b3b6d` |

A1 median staging through receipt was 25.920 ms, including 2.739 ms median RUN to DONE (UNPINNED).
The [public fixtures](../tests/console_loader/README.md) include offline A6 cleanup tests.
A6 through A10 remain unresolved on hardware in this snapshot. New measurements must wait for A7.
The sections below describe the target design. Values marked *(tune)* are provisional.

## 1. What it is

One loader ROM stays on the SummerCart64 (SC64). The PC sends it small test programs ("payloads") and inputs over USB.
The loader runs them, returns results, cleans up and waits for the next one.

Today every test is a ROM: build, upload, reset, wait, read back. On 2026-12-27, 12 ROM runs produced 432 observations
(36 per run). The loader removes the build, upload and reset from most tests.

**Goals**
1. Send, run and read back a payload with no reset.
2. Survive any payload that a warm reset can recover from, with no person involved.
3. Never let one test silently change the next one's answer.
4. Give timing results that match a standalone ROM.
5. Keep today's evidence rules: manifest, host nonce, sequence number, sealed predictions.

**Not covered:** cold boot, reset/boot behaviour and initial power-on state. Those stay as standalone ROMs. The loader
does not prove anything by itself; it collects observations from this one console.

## 2. Overview

```
PC (ai)                              SC64 cart                      N64
runner.py --- USB: MEMORY_WRITE ---> SDRAM: payload, inputs --PI--> loader (high RDRAM)
          --- USB: AUX_WRITE ------> AUX register -------- poll --> copy, check, clean, run payload
          <-- USB: AUX_DATA packet - AUX register <---------------- "done"
          <-- USB: MEMORY_READ ----- SDRAM: results, black box <--- results
reset.py ---- ESP32 pin -----------------------------------------> reset button line
```

SC64 facts used here are from its docs (`01_memory_map.md`, `02_n64_commands.md`, `03_usb_interface.md`):
- The PC can read and write cart SDRAM at any time.
- `AUX` is a 32-bit message register in each direction. It has **no flow control**, so we use strict ask/answer.
- Values `0xFFxxxxxx` are reserved: ping `0xFF000000`, halt `0xFF000001`, reboot `0xFF000002`. The loader answers them.
- SC64 registers lock again on every console reset. The loader must unlock them at each boot
  (`KEY` = `0x5F554E4C`, then `0x4F434B5F`).
- The N64 can write cart ROM space only when `ROM_WRITE_ENABLE` is on.

Order at session start (AGENTS.md 4.3): `upload` -> ROM writes on -> `reset`.

## 3. Memory layout

### Cart SDRAM (USB address = offset; N64 uncached address = `0xB0000000 + offset`)
| Offset | Size | Use | Writer |
|---|---|---|---|
| `0x0000_0000` | up to 1 MiB | Loader ROM | PC, at upload |
| `0x0200_0000` | 1 KiB | Job descriptor | PC |
| `0x0200_0400` | 1 KiB | Loader status | N64 |
| `0x0200_0800` | 2 KiB | Black box (section 6) | N64 |
| `0x0201_0000` | 64 KiB | Payload | PC |
| `0x0210_0000` | 4 MiB | Inputs | PC |
| `0x0250_0000` | 4 MiB | Results | N64 |

This stays clear of the areas the current probes use (`0x0300_0000`-`0x0300_5FFF`, nonce at `0x03F0_0FC0`) and the
last 128 KiB of the ROM window.

### N64 RDRAM (8 MiB needed; the loader refuses to start on 4 MiB)
| Address | Use |
|---|---|
| `0x8000_0000`-`0x8000_01FF` | Exception vectors, reinstalled before every job |
| `0x8000_0400`-`0x803F_FFFF` | **Payload area, same layout as `tests/hw_probes/linker.ld`** |
| `0x8040_0000`-`0x806F_FFFF` | Inputs and results staging |
| `0x8070_0000`-`0x807F_FFFF` | Loader code, data, stack, fault record |

The boot ROM starts at `0x8000_0400` as today, then the loader moves itself to high memory. Payloads therefore link at the
**same address as our standalone ROMs**, so the same measured assembly can be used in both and compared directly.
A thin `probe_main` wrapper is needed, because current probes publish through `n64p.c` and then halt.

## 4. Messages

### Job descriptor (big-endian 32-bit words; `magic` is written last)
| Field | Meaning |
|---|---|
| `magic`, `version` | `JOB1`, 1 |
| `session`, `seq` | Session id; job number, strictly increasing |
| `nonce_hi`, `nonce_lo` | Fresh random value per job, echoed in the result |
| `class` | F, T or X (section 5) |
| `flags` | owns vectors, expects a fault, checksum mode |
| `payload_len`, `payload_crc`, `entry` | Program |
| `input_len`, `input_crc`, `result_max` | Data |
| `case_first`, `case_count` | Which cases to run, so a batch can be split |
| `budget_ticks` | Time limit in `Count` ticks |
| `expect_cause` | For tests meant to fault |
| `clean_profile` | Which clean-up set to run |
| `desc_crc` | CRC-32 of the words above |

### AUX words
`0xTTSSSSSS`: `TT` = type, `SSSSSS` = low 24 bits of `seq`.

| Type | Direction | Meaning |
|---|---|---|
| `0x10` RUN | PC -> N64 | Descriptor is ready |
| `0x20` HELLO | N64 -> PC | Booted; status block says why |
| `0x21` ACCEPT / `0x22` REJECT | N64 -> PC | CRC, size and version checked |
| `0x23` DONE / `0x24` FAULT | N64 -> PC | Result block committed |

### One job
1. PC writes payload, inputs and descriptor, reads them back, writes `magic`, sends RUN.
2. Loader checks every CRC and range. Bad -> REJECT, nothing runs.
3. Loader copies payload and inputs to RDRAM and checks the CRC **again from RDRAM**.
4. Loader sends ACCEPT, writes "RUNNING seq" to the black box, cleans state (section 7), jumps to the payload.
5. Payload returns, or the fault path is taken.
6. Loader saves results: body first, read back, then CRC, then `magic` last (as `n64p.c` does today).
7. Loader checks its own code CRC, publishes completion in status, then sends DONE or FAULT.
   The first 40 status bytes are ten big-endian words in order. They contain `STA1` (published last),
   version 1, session, seq, nonce high and low, kind (DONE or FAULT), JOB1 CRC, RES1 CRC and
   CRC-32/ISO-HDLC over the first 36 bytes with final magic. A valid RES1 alone cannot distinguish
   a lost DONE from a loader that stopped after a failed self-check. Require both records even on timeout.
8. PC reads the result, checks nonce, `seq` and CRC, and stores it.

A repeated `seq` is never run twice; the loader answers with the stored outcome. Lost messages are therefore safe to
resend. If DONE is missed, the PC reads the status block once at the deadline before deciding anything failed.

## 5. Job classes

| Class | For | Console watchdog | USB during run | Clean-up |
|---|---|---|---|---|
| **F** functional | Values and flags (COP1, RSP maths) | On | Allowed between cases | Full before each job, light between cases |
| **T** timing | Cycle counts, DMA length, hazards | **Off** | **None** | Full before every job |
| **X** risky | TLB faults, bad addresses, odd cache ops | Off | None | **Warm reset before and after** |

The console watchdog is the `Compare` timer interrupt. It disturbs timing and cannot fire with interrupts off, so T and X
rely on the PC's deadline only. Tests of `Count`, `Compare` or interrupts must be class T or X.

## 6. Crash handling

### Black box
A 2 KiB area in cart SDRAM, written before each risky step: session, `seq`, case number, phase
(`IDLE, LOADING, CLEANING, RUNNING, SAVING`), and on a fault all registers, `Cause`, `EPC`, `Status`, `BadVAddr`, `FCSR`
and the first and last fault. The cart keeps its own power, so this should survive a console reset (**to confirm: A4**).
Class F updates the case number per case. Class T never writes it inside a measured region.

### Ladder
| Level | Trigger | Action |
|---|---|---|
| 1 | CPU exception | Handler saves state using only `$k0/$k1`, returns to the loader on its own stack, sends FAULT |
| 2 | Class F runs over budget | Timer interrupt ends the job the same way, marked `TIMEOUT` |
| 3 | PC deadline passes (budget + 2 s *(tune)*) | PC reads the black box, saves it, pulses reset, waits for HELLO |
| 4 | No HELLO in 10 s *(tune)* | One more reset, then stop USB, re-upload the loader, ROM writes on, reset |
| 5 | Still nothing | **Stop the queue and ask for a power cycle.** No further attempts |

After any fault, timeout or reset the loader is rebuilt from the cart's copy and must pass the canary (section 7).

### Rules
- **Quarantine:** a job that crashes twice is set aside by payload + input hash and not retried automatically.
- **Find the culprit:** a crashed class F batch is split in half using `case_first/case_count` until one case remains.
- **Reset limit:** at most 20 resets in a session *(tune)*, then stop. This catches a crash loop.
- **An expected fault is a result.** If `expect_cause` matches, it is a normal pass, not a crash.
- **A crash is never read as an answer.** Cases without a committed result are "no data".
- **Overwritten loader:** the loader checks its own CRC after each job. On a mismatch it does not try to continue; it
  marks the black box and spins, and level 3 recovers it.

### What a reset may not fix
Some hangs may stop the bus itself, and NMI does not reset the RCP. I do not know which of our tests can cause that. Class X
starts with a short list and grows only as each one proves recoverable.

## 7. Leftover state

### Cleaned before each job (full profile)
| Part | Action | Can we check it? |
|---|---|---|
| CPU registers, HI/LO | Set to fixed values | Yes |
| COP0 `Status, Cause, Compare, Watch, EntryHi, PageMask, Wired, TagLo` | Set to boot values from `boot.S` | Yes |
| TLB, 32 entries | Unmapped, each with a different address | Yes, `tlbr` |
| FPU registers, `FCSR` | Zeroed | Yes |
| COP2 latch | Written with a known value | Yes |
| LL/SC link | Cleared with `eret` | Indirectly |
| D-cache | Written back, then invalidated; I-cache invalidated | Tags |
| RSP | Halted, DMA waited out, status cleared, DMEM/IMEM zeroed | Yes |
| RSP vector registers, accumulator, divider | Reset by a small RSP program | Yes, by storing them back |
| RDP | Wait for idle, clear status | Status only |
| MI, PI, SI, AI, VI | Masks off, DMA idle, interrupts cleared, PI timing set to fixed values | Yes |
| Payload RAM | Filled with a pattern over the declared area | Yes |

The loader reads back everything readable and records the outcome as a **clean receipt** in the result. A failed receipt
means no run: reset and try again.

### Cannot be set
`Random`, `Count` phase against the RCP, DRAM refresh phase, RDP internals and texture memory. These are listed in every
manifest as uncontrolled, never assumed equal.

### Catching what we missed
1. **Canary:** a fixed set of tests with known answers runs at session start, every 50 jobs *(tune)* and after each reset.
   If it changes, every result since the last good canary is thrown out.
2. **Two orders:** each batch runs forward and in a shuffled order. A case that differs is "order-dependent" and is rerun
   with a reset before it. We already have order-control probes to build on.
3. **Standalone sample:** a random 1% of cases, at least 20 *(tune)*, also run as an ordinary ROM.
4. **Any surprise** that disagrees with the model must be reproduced by a standalone ROM before we call it a finding.

## 8. Timing tests

`Count` ticks at half the CPU clock, so a single reading cannot resolve one cycle.

**Before the run:** interrupts off, video off (so it is not reading RAM), audio and serial idle, no USB traffic. The PC sends
RUN and stays silent until DONE or the deadline.

**Measuring**
1. Payload code sits at a fixed address and cache alignment, recorded in the manifest.
2. An untimed first pass fills the caches, or they are invalidated on purpose. The job states which.
3. An empty version of the same kernel is timed in the same job. Both numbers are stored raw; subtraction happens on the PC.
4. The instruction is repeated 1, 2, 4, 8... times. The slope gives cost per instruction and removes fixed overhead.
5. A start delay of 0-15 `nop`s moves the kernel against the clock and exposes half-tick effects.
6. Each point runs 64 times *(tune)*. **All readings are kept**, never only an average.
7. Results stay in RAM and are written to the cart only after the last reading.

**Accepting a number:** the spread is explained (for example, two values one tick apart). If it is not, the result is
"unstable", not rounded. A new kernel must first match its standalone ROM's set of readings. Tests of cart bus speed need extra
care, because the PC and N64 share cart memory.

## 9. Large sweeps

The payload generates inputs from a seed or range, runs the instruction and folds results and flags into a 64-bit hash per
batch of 4,096 *(tune)*. The model produces the same hashes on the DGX CPU slots. Batches that differ are rerun with full output.

- Equal hashes are strong evidence, not proof; the report says so and gives the batch size.
- The hash uses integer instructions only, so it does not touch the FPU under test.
- The canary includes a deliberately wrong batch that must be caught.
- Good candidates are single-input, single-precision operations (`SQRT.S`, `CVT`), which have 2^32 inputs per rounding mode.

## 10. PC side

`tools/console_loader/`
| File | Job |
|---|---|
| `cart.py` | USB client. Must **queue** incoming async packets; `sc64raw.py` discards them, and is marked untested on hardware |
| `session.py` | Lock, preflight, upload, handshake, recovery ladder |
| `job.py` | Build and check descriptors and results |
| `runner.py` | Run a folder of jobs: canaries, two orders, quarantine, splitting |
| `evidence.py` | Manifests and sealing in the current format, plus the fields below |
| `fake_cart.py` | Simulated cart and loader for tests, with injected faults |

`tests/hw_probes/loader/`: `loader.S`, `loader.c`, `clean.S`, `fault.S`, `rsp_clean.S`, `payload.ld`, `payload_entry.S`.

It runs as a foreground command holding the existing `/tmp/rattlen64-lab.lock`. It is not a service, and one process owns the
USB port for the session. Results are written as they arrive, so an interrupted session resumes at the next `seq`.

**Added to each manifest:** loader ROM hash, payload hash, input hash, class, clean receipt, position in the session, resets
and faults so far, canary result, prediction hash. Results are labelled `via=loader` and are never pooled with standalone,
cold-boot or other-session results without saying so.

## 11. Build order and pass tests

Each step must pass before the next.

| Step | Build | Pass test |
|---|---|---|
| 1 | PC side against `fake_cart.py` | Handles lost, repeated and corrupt messages, hangs, and a kill mid-job; no result is ever invented |
| 2 | Loader boot, HELLO, RUN, DONE | **A1** 1,000 empty jobs in a row, every nonce and CRC right |
| 3 | Fault path and ladder | **A2** address error, bad instruction and TLB miss each return FAULT and the next job works. **A3** an endless loop with interrupts off is recovered by reset, unattended. **A4** the black box survives that reset. **A5** a payload that overwrites the loader is detected and recovered |
| 4 | Clean-up and canary | **A6** "dirty" payloads change each part in section 7 on purpose; the next job sees clean state. With the clean-up switched off, the test must fail |
| 5 | COP1 payload | **A7** all 432 observations of 2026-12-27 match exactly, in both orders |
| 6 | Timing | **A8** the existing `cycle` and `timer` kernels give the same readings as their standalone ROMs. **A9** deliberate USB traffic during a run is tried once, to measure how much it matters |
| 7 | Sweeps | **A10** a planted wrong result is found and narrowed to one input |

First real use after step 5: COP1 `MUL`, including the operand pair that blocks Window 66. Then `DIV/SQRT/CVT`, RSP, DMA.

## 12. Unknowns to settle first

1. Real USB speed and job round-trip time. No speed-up is promised until step 2 measures it.
2. Whether ROM writes stay enabled across a console reset. A note in `sc64raw.py` says so from source; not tested by us.
3. Which hangs a warm reset cannot clear.
4. Whether polling `AUX` between jobs affects later timing. A8 would show it.

## 13. Limits and safety

- Warm resets only, through `reset.py`, which refuses to drive a busy pin. Power cycles need a person.
- No SC64 firmware or flash commands (`F`, `f`, `P`) and no SD card writes; `cart.py` does not implement them.
- Hermes stays off the hardware. It may prepare job files; a person or an approved session runs them.
- One console, one cart: results describe this unit until repeated on another.

## Sources
- SummerCart64 docs: https://github.com/Polprzewodnikowy/SummerCart64/tree/main/docs
- [Loader implementation and fixture notes](../tests/console_loader/README.md)
