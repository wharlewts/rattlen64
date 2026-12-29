# Headless Mupen64Plus comparison on the platform probes

**An external interpreter helps triage functional differences, but it is
slower than our runner and cannot settle timing questions.** Across three
timed four-worker sweeps of all 98 platform images, our release runner
took a median **6.28 seconds** (6.40, 6.28, 6.18 s) while the installed
Mupen64Plus 2.6 pure interpreter took **20.69 seconds** (20.61, 21.58,
20.69 s) and reproduced the exact same results every time. Keep our
runner first, launch the external interpreter in parallel as a
differential check, and never treat emulator agreement as physical
hardware proof or a speedup for formal proofs.

## Adapter and isolation

The [driver](m64_compare.py) runs each probe inside a disposable
`bwrap` child ([worker](m64_worker.py)) against
`libmupen64plus.so.2` (`2.6.0-2build1`, pure interpreter
`R4300Emulator = 0`, 8 MiB RDRAM, dummy video capture). Two
compatibility gaps in that core are handled at fixed breakpoints without
altering measured code:

1. **Blank IPL3 header.** At `0xA4000040`, the core leaves the first
   64 bytes of SP DMEM zeroed; the worker verifies those words are zero
   and copies the ROM header bytes into place.
2. **Emulator-only detection word.** At `0x80000400`, the worker checks
   that `probe_emux_detect` still holds the exact four-instruction
   sequence (`0x42800060` at `detect + 4`) and replaces that one
   instruction with `nop` so the core does not stop on our custom exit
   instruction. The halt loop at `0x80000674` is verified before
   execution and used to read back `g_n64p_words`.

Any corrupted block, nonce mismatch, CRC error or unexpected breakpoint
is classified as `invalid-block` or an explicit stop status, never as a
guest value difference.

## Sweep results

The [first-difference receipt](m64-first.json) covers all 49 platform
groups in normal and silent modes (98 images). The
[full-observation receipt](m64-observe.json) rebuilds 47 groups (94
images, excluding `next_cpu` and `next_sp`, which stop early in the
core) with `-DN64P_OBSERVE` so every word after the first difference is
recorded alongside our release runner (`reference_sha256`
`f41a12f485bf10d5f51e975e12343e29849fd8a4e3ec9ce64a8858d700552b3e`). Three
four-worker observation sweeps took 28.34, 27.57 and 26.84 seconds
(median **27.57 s**) with byte-identical JSON output.

| Sweep | Images | Outcome |
|---|---:|---|
| [First difference](m64-first.json) | 98 | 34 matched, 60 different, 2 `index-stop` (`next_cpu`), 2 `worker-error` (`next_sp`) |
| [Full observation](m64-observe.json) | 94 | 93 complete (8,667 records, 2,408 differences), 1 `invalid-block` (`next_line-silent`) |

Every normal/silent pair except `next_line` produced identical difference
lists. On `next_line`, normal completed with four differences
(`1261.1`, `1262.1`, `1262.3`, `1263.3`), while `next_line-silent`
reported `3` instead of `0x4c4e3031` at `1260.0` in first-difference
mode and failed block validation in observation mode.

## Cross-check against existing console captures

Checking the functional differences against archived warm captures from
our [initial regression](../../docs/validation/platform-regression.md)
and [follow-up campaign](../../docs/validation/platform-followup.md)
shows that the external core disagrees with physical hardware on these
cases while agreeing with our model on several open timing probes:

| Probe | Console warm captures | Mupen64Plus 2.6 pure interpreter |
|---|---|---|
| `next_rg` | 22/22 matched (0 diffs) | 3 diffs in case 1023 (`1023.1`, `1023.3`, `1023.5`): cached reads after uncached writes see RDRAM instead of the cached line |
| `next_fp` | 39/39 matched (0 diffs) | 6 diffs in case 1028 (`1028.1`, `1028.3`, `1028.5`, `1028.7`, `1028.9`, `1028.10`): missing FCSR Inexact and Divide-by-Zero cause/flag bits |
| `next_exc` | 123/123 matched (0 diffs) | 14 diffs in cases 1205–1206: ordinary and delay-slot unaligned `lw` AdEL fields all read zero (SYSCALL and TLB matched) |
| `next_line` | 23/23 matched (0 diffs) | 4 diffs in normal mode (`1261–1263`); `invalid-block` in silent observation mode |
| `next_cpu` | 45/45 matched (0 diffs) | `index-stop` when writing `32` to CP0 `Index` |
| `next_sp` | 42 records (1 diff at `1037.2`) | `worker-error` abort |
| `next_gap`, `next_fine`, `next_ip`, `next_phase` | Unresolved warm console diffs | 0 differences against our model (`matched` / 0 changes) |

Several additional groups that passed all warm console checks
(`next_ai`, `next_fifo`, `next_queue`, `next_irq`, `next_fill`,
`next_burst`, `next_edge`, `next_join`) also diverged in Mupen64Plus.
Conversely, matching Mupen64Plus on `next_gap`, `next_fine`, `next_ip`
and `next_phase` did not resolve the hardware discrepancies on those
probes.

## Verification

From `tests/hw_probes`, check both archived receipts and the negative
controls for nonce, CRC, layout and sequence validation:

```sh
python3 -B -m unittest test_m64_compare
```

To rerun a live comparison on freshly built images, choose a private
output directory outside Git:

```sh
python3 -B m64_compare.py "$PRIVATE/first" --workers 4
python3 -B m64_compare.py "$PRIVATE/observe" --images "$OBS_IMAGES" \
  --observe --reference ../../tools/nemu64_runner/target/release/nemu64_runner --workers 4
```

Scope is cold synthetic `I_boot`, 8 MiB RDRAM, no controller input,
15-second per-image child timeout, `libmupen64plus2` `2.6.0-2build1`
pure interpreter (`core_sha256`
`3ae04e66791cef3524c90ef777bb4a6482b33bd251e9934fab73e3a23bf35dd6`). No
new physical console captures or proof axioms. Timing remains UNPINNED.
