# Wave 9 survivor inventory

**Original manifests unverified.** The repository history and available local archives contained
[Wave 6 totals](../../VALIDATION.md) and the [Wave 9 tables and nine names](../../docs/validation/wave9-mutation-hardening.md).
They did not supply the original plans, source bindings or worker streams. The files here
are independent reconstructions on three inferred Git snapshots. Keep the historical
scores separate. All three panels are spent and the release gate remains open.

## Seed 20261235

| Candidate snapshot | Historical report | Reconstructed plan |
|---|---|---|
| Wave 6 `36c38063c350242c87bd3610e4e3eafad1c7f204` | 78/107, VR4300 7/9 | [108 annotated edits](wave9/36c3806.json) |
| Before Wave 9 `2a0406ff219470259a150979878e5ac6bcd47468` | 77/108, VR4300 7/9, one invalid | [108 annotated plus one unannotated edit](wave9/2a0406f.json) |

The [Wave 6 stream](wave9/36c3806.jsonl) reproduces 78 kills, 29 survivors and one
invalid. The [pre-Wave 9 stream](wave9/2a0406f.jsonl) reproduces 77 kills, 31 survivors
and one invalid. Both unmodified controls passed on each tree, with zero timeouts
and zero equivalence exclusions. Both classify `cop0_tlb-E4` as invalid.

The 99 non-N64 records and verdicts match exactly. N64 accounts for the full
difference. Wave 6 kills E2 and E8 for 2/9. The later tree kills only E8 for
1/9 annotated and 0/1 unannotated. All nine annotated N64 IDs change sites.
Only `step_rsp_n64` repeats the same edit, moving from E9 to E7. The second plan adds
`n64-N1` in `default_rect_rgb` after the Wave 7 renderer changes. These are different
denominators and different programs. The generator and its scanner are identical on all
three revisions. The Wave 9 note about `rsp-E7` in `store_packed` describes **20261235**.

## Seed 20261236

The [plan](wave9/ff4a16e.json) binds the entire crates tree at
`ff4a16e9db11bdafb393c380a7eb0e7e2dff44ca` using `mutate.digest`.
The separate clean-room `tree_digest` is
`8aa70139b0e0f138077eb2c33332ade823623864c50a8d086a19ebc995a69208`.
The [worker stream](wave9/ff4a16e.jsonl) includes both unmodified controls.
Each crate has nine annotated draws and zero unannotated draws. Read suffix 2 in the
RSP row as `rsp-E2`. The raw score includes every survivor, with no equivalent
exclusions. A failed proof establishes rejection only.

| Crate | Killed suffixes | Survived suffixes | Invalid suffixes | Killed / valid |
|---|---|---|---|---|
| bits | 1–9 | — | — | 9/9 |
| bus | 4–9 | 1,2,3 | — | 6/9 |
| cop0_tlb | 1–5,7–9 | 6 | — | 8/9 |
| cache | 2–5,7,8 | 1,6 | 9 | 6/8 |
| rdp | 1–4,6–9 | 5 | — | 8/9 |
| pif | 2,4–7,9 | 1,3,8 | — | 6/9 |
| vi_ai | 1–7,9 | 8 | — | 8/9 |
| history | 1–9 | — | — | 9/9 |
| vr4300 | 3,6,8,9 | 1,2,5 | 4,7 | 4/7 |
| rcp_dma | 1–9 | — | — | 9/9 |
| rsp | 1,4,5,6 | 2,3,7,8,9 | — | 4/9 |
| n64 | 4,7,9 | 1,2,3,8 | 5,6 | 3/7 |
| **Total** | **80** | **23** | **5** | **80/103** |

Both unmodified controls proved. No proof timed out. Each invalid changed a match
pattern and triggered the parser diagnostic `expected =>`. No invalid counted as a kill.

## Witnesses

The [runner](wave9_witness.py) exposes selected private symbols identically in every
disposable build. It checks all 23 observations on an unedited control and again
on each single edit. The [records](wave9/witness.jsonl) bind package sources,
binary, stdout and all observed values. The [synthetic states](wave9_witness.rt)
use empty ROM, 4 MiB NTSC CIC-6102, default 4 kbit EEPROM and no input stream.
Each CPU example executes one VR4300 instruction. Other examples call helpers
directly. These differences establish model observations only. Reachability from
reset and agreement with hardware remain open.

| ID | State and field | Control → edited |
|---|---|---|
| bus-E1 | DP status 2, write 4 at offset 12, status | 0 → 2 |
| bus-E2 | SP status 0, write 256 at SP_STATUS, status | 64 → 0 |
| bus-E3 | PIF RAM byte 0 holds 42, physical read at 0x1FC007C0 | 42 → 0 |
| cop0_tlb-E6 | KX enabled, XKPHYS 0x9000000000000000, cached flag | 0 → 1 |
| cache-E1 | D line 0 valid with tag 0, hit writeback invalidate at 0, valid | 0 → 1 |
| cache-E6 | I line 0 valid with tag 1, hit invalidate at 0, valid | 1 → 0 |
| rdp-E5 | DPC_START 0 then DPC_END 8 over one zero command, current | 8 → 0 |
| pif-E1 | Controller Pak block 0x100 starts with 42, first reply byte | 42 → 0 |
| pif-E3 | Controller 0 and Pak present, 3-byte read request, 33-byte reply, status | 0 → 128 |
| pif-E8 | 4096 zero bytes, IPL3 CRC over bytes 64 through 4095 | 3904390781 → 0 |
| vi_ai-E8 | AI control write 1, DMA enabled | 1 → 0 |
| vr4300-E1 | SDR r2,0(r1), r1=0 and r2=42, byte 0 | 42 → 0 |
| vr4300-E2 | DSUB −1 minus −2, exception | 0 → 12 |
| vr4300-E5 | SDR outside a branch, delay slot flag | 0 → 1 |
| rsp-E2 | VCL, VCO=VCE=1, lanes 255 and 1, destination lane 0 | 65535 → 255 |
| rsp-E3 | LWC2 subop 8, offset 1, DMEM byte 16 holds 2, VPR2 lane 0 | 256 → 0 |
| rsp-E7 | VCH, all lanes 3 and 1, VCO | 65280 → 65280 |
| rsp-E8 | Rsp::new, delay slot flag | 0 → 1 |
| rsp-E9 | XORI r2,r1,1 with r1=1, r2 | 0 → 1 |
| n64-E1 | Eight-byte live DMA from 0 to 0, RDRAM byte 1 holds 42, DMEM byte 1 | 42 → 0 |
| n64-E2 | Fill cycle, 32-bit pixel (0,1), width field 0, framebuffer word at 4 | 0x12345678 → 0 |
| n64-E3 | Running RSP, DMEM byte 2 holds 1, uncached word at 0x04000000 | 256 → 16 |
| n64-E8 | Pipeline, VI ctrl 2, origin and physical address 0, no fill, service counter | 35 → 31 |

**Separate equivalence review.** At `rsp/src/valu.rt` line 447, the same-sign VCH branch
changes only the bit index passed to `set_bit`. For all eight lanes, wrapping
`i + 8` and wrapping `i - 8` in u32 have identical low four bits because 16 divides
both the difference and the wrap modulus. Line 47 uses the index only as `bit & 15`.
The mask and bit value are unchanged, so every lane update and the final state agree.
The equality of two test outputs alone would be insufficient. The independent agent review retained
the raw 80/103 score and applied [one exclusion](wave9/reviewed-eq.json) separately.
That gives 80/102, with 22 survivors, one equivalent, five invalids and no timeouts.
RSP alone changes from 4/9 to 4/8. Neither result meets the release thresholds. All 22 other rows supply distinguishing states.
Pipeline service is an unpinned timing observation.

The [repeat](wave9/repeat.jsonl) matched all 24 IDs, package source hashes,
observations and stdout hashes. All 24 rebuilt binary hashes differed from the
first build. Independent SHA-256 checks agreed on all 24 repeat binaries.
Binary reproducibility remains open.

When porting to `0091d7a`, verify the full source and context again. The RDP E5
site moves from line 309 to 315. Two identical lines in one function occur for
cache E6 (64 versus 75, select invalidation at 64) and RSP E7 (439 versus 447,
select same-sign subtraction at 447). Do not relocate by text alone.

## Reproduction

From the repository root, use an empty temporary directory with adequate space.
This checks all plans and reconstitutes the disposable witness source trees.
The same command without `--sources` checks the archived receipts alone.

```sh
set -eu
m=tools/proof_mutation
work=$(mktemp -d)
export TMPDIR="$work"
for rev in 36c3806 2a0406f ff4a16e; do
    mkdir "$work/$rev"
    git archive "$rev" crates | tar -x -C "$work/$rev"
done
python3 -B "$m/wave9_inventory.py" --sources "$work"
for rev in 36c3806 2a0406f ff4a16e; do
    python3 -B "$m/mutate.py" score --mutants "$m/wave9/$rev.json" --results "$m/wave9/$rev.jsonl"
done
python3 -B "$m/mutate.py" score --mutants "$m/wave9/ff4a16e.json" \
    --results "$m/wave9/ff4a16e.jsonl" --equivalent "$m/wave9/reviewed-eq.json"
```

With the proof toolchain available, use a fresh directory for each replay.
The original reconstruction used 900 seconds per proof. Each surviving own-crate
proof requires the dependent N64 proof unless the crate is N64 or history.

```sh
mkdir "$work/jobs"
export RAYON_NUM_THREADS=8
python3 -B "$m/mutate.py" run --crates "$work/ff4a16e/crates" \
    --mutants "$m/wave9/ff4a16e.json" --scratch "$work/jobs" \
    --workers 10 --timeout 900 --out "$work/results.jsonl"
python3 -B "$m/mutate.py" score --mutants "$m/wave9/ff4a16e.json" --results "$work/results.jsonl"
RAYON_NUM_THREADS=4 python3 -B "$m/wave9_witness.py" --crates "$work/ff4a16e/crates" \
    --plan "$m/wave9/ff4a16e.json" --workers 4 > "$work/witness.jsonl"
```

For each 20261235 proof replay, substitute the corresponding revision for
`ff4a16e` in the proof command, set `RAYON_NUM_THREADS=5` and use `--workers 5`.
Use a new jobs directory and output file for each. The witness runner accepts
only the ff4a16e plan.

Compare verdicts by ID and observations by field. Worker completion order and
durations vary. The checked hashes bind the retained run only.
