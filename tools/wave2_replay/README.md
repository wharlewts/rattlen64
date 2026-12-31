# Wave 2 offline model replay

**G2 remains open.** The candidate reproduced 498 of 535 archived default-mode
blocks including step counts. The other 37 changed both records and steps.
Across 32,944 decoded rows, 32,652 were identical and 292 changed.
[changes.csv](changes.csv) lists every changed profile, ROM and record hashes,
exact horizons, changed row counts and peer comparisons. No change is waived.

## Run with private inputs

From the repository root, set `CORPUS` to the private directory containing
`sweep_all.py` and `wave2_{cop0,cpu64,mmio,rsp}`, `RUNNER` to the pinned
candidate executable, and `SCRATCH` to an existing private directory outside
both trees. Each output directory must be new. Run the following in Bash.

```bash
TMPDIR="$SCRATCH" python3 -B -m unittest tools.wave2_replay.test_replay || exit 2
status=0
for lane in archived fresh; do
    for action in freeze run verify; do
        rc=0
        python3 -B -m tools.wave2_replay "$action" --lane "$lane" \
            --root "$CORPUS" --runner "$RUNNER" --out "$SCRATCH/v2-$lane" \
            --workers 4 || rc=$?
        printf '%s %s exit=%s\n' "$lane" "$action" "$rc"
        if [ "$rc" -gt 1 ]; then exit "$rc"; fi
        if [ "$rc" -eq 1 ]; then status=1; fi
    done
done
cmp "$SCRATCH/v2-archived/changes.csv" tools/wave2_replay/changes.csv || exit 2
exit "$status"
```

Freeze checks the eight sweep archives, six metadata files, sweep source,
candidate and original images. The sweep script is hashed only. COP0 uses
the merged matrix after checking it against the original plus both rerun
entries. The original `w2_e07_prio_cpu0_vs_ri_adel` transport failure and
`w2_m23_ifetch_adel` block belong to superseded ROM hashes. Neither enters
the denominator twice. CPU64 and MMIO include five and six followups.
[archives.json](archives.json) pins the private inputs.

Run writes each verified image to a disposable sparse copy with a big-endian
64-bit nonce at `0x03f00fc0`. Archived mode reuses each software invocation's
nonce for exact step comparison. Fresh mode generates independent nonzero
nonces to check observation stability. Both use `nemu64_runner boot.z64 50000000`
without flags, 20 seconds per process except the 15-second MMIO followups.
This boots `PowerOn::ipl3_8mb_for_rom`, NTSC, 8 MiB, EEPROM 4K, P1 connected,
zero pad input. The sweep's controller attachment field applied to peers.
The archived Rattle command supplied no controller flag.

Verify regenerates the plan and receipt from private inputs and logs.
It validates the final EMUX exit, step bound, N64P v1 header, 8 MiB cold
boot, CRC, trailer, sequence and every nonce echo. Each record hash covers
eight big-endian words per row, excluding the echoed nonce. Exact requires
the archived count, hash, mode, verdict and step count. Run and verify
return 1 on any nonexact result, including timeouts and undecodable logs.
An invalid plan, receipt or argument returns 2. Freeze returns 0 on success.
Keep logs, plan, receipt, metadata and ROMs private. The hashes bind the
recorded artifacts and do not independently attest execution.

For changed blocks, the tool combines archived self-differences and
disagreements. When equal observe fields were omitted, it tries copying
one current field into both slots. Attribution requires the resulting
**entire** block to match the prior SHA-256. All 37 were recoverable.
Peer comparisons similarly require a reconstructed peer block to match
its own archived digest. Unrecoverable changes remain unlocalized.
`all_available_before` and `all_available_after` count changed rows where
every recovered peer agrees with the prior or candidate value respectively.

## Measurements on 2026-12-31 UTC

| Group | Exact profiles | Changed profiles | Changed rows | Archived steps | Candidate steps |
|---|---:|---:|---:|---:|---:|
| COP0 | 125 | 3 | 9 / 3,552 | 13,161,582 | 13,161,587 |
| CPU64 | 124 | 9 | 98 / 9,336 | 30,253,746 | 30,253,762 |
| MMIO | 121 | 13 | 127 / 10,575 | 45,051,384 | 45,051,647 |
| RSP | 128 | 12 | 58 / 9,481 | 38,689,319 | 38,689,357 |
| Total | 498 | 37 | 292 / 32,944 | 127,156,031 | 127,156,353 |

Archived inputs ran 16:40:34–16:40:50. Fresh inputs ran 16:41:05–16:41:20.
Fresh replay used 127,155,920 steps. Versus the archive, one profile was
exact, 497 changed steps alone, and the same 37 changed both. Comparing
candidate runs directly, 533 step counts changed and every normalized block
was identical. Both had zero process failures, timeouts, budget stops or
invalid blocks. Both preserved 531 observe-diffs, three complete and one
normal matched verdict. Observe fields carry probe data. Their inequality
alone does not signal a failed assertion. Only auxiliary and detail words
changed. No fail flag, expected word or observed word changed.

The archived replay's 32,050 rows in exact profiles and 602 unchanged
rows in changed profiles give 32,652 identical rows. The summary partitions
decoded rows into `same_records`, `changed_records` and `unresolved_records`.
The last counts all decoded rows from differing blocks whose baseline
could not be recovered. Both runs had zero unresolved rows. Undecodable
profiles have separate failure statuses.

Both runs and both receipt checks returned 1. Eleven unit tests
passed. A modified receipt, repeated run in an existing output, and wrong
lane each returned 2 in separate CLI controls. Integer metadata, nonce
and start time each reproduced exit 1 before type checks and exit 2
afterwards on separate copies of the archived output. The archived peer inventory
had nine timeouts, one cycle timeout, 15 worker errors and 12 panics.
Those sessions supply no observations. No peer engines or hardware ran.

## Adjudication

Of the 292 changed rows, 287 already had a disagreement among decoded
engines. All available peers favored the candidate on 27 rows (15 with
three peers and 12 with two). Five rows lost prior unanimous agreement.

| Case | Available peers | Change and assessment |
|---|---:|---|
| `5552.2` | 3 | Wired=32 TLBWR probe P-bit changed from 0 to 1. The promoted probe tested 33 and 48. The 32 boundary remains open. |
| `5156.48`, `5157.63` | 2 | SP DMEM SDL+0 and SDR+7 retain the second word `a4a5a6a7` instead of writing `55667788`. ares timed out. Followups `5716.7` and `5717.22` split 1–2 for the candidate. The promoted probe tested SDL+1 and SDR+4. Both aligned cases remain open. |
| `8211.8`, `8220.0` | 2, 3 | SI post-transfer readback advanced by `0x38`, consistent with the later 4808 correction in `b4d6bb1`. gopher64 panicked on the first profile. |

The [Wave 2 tie-break](../../docs/validation/wave2-silicon-tiebreak.md)
and [promoted assembly](../../tests/hw_probes/probes/next_silicon2_asm.S)
cover narrower probes. They explain the direction of several changes.
The following groups identify related fixes and keep untested variants open.

| Profiles in the CSV | Rows | Related correction or unresolved scope |
|---|---:|---|
| COP0 m16, t18, t20 | 9 | 4513 user DMFC0 and 4504 invalid TLB writes. Supervisor mode and other Wired values extend beyond the promoted cases. |
| CPU64 026, 130, 131 | 52 | 4506 shifted SP stores. The aligned exceptions above require separate adjudication. |
| CPU64 033, 034, 062, 063, 129, 132 | 46 | 4507 cart SC/SCD results and immediate LLAddr hazards. The latter were excluded from 4503 promotion and modeled in `b4d6bb1`. |
| MMIO 105, 107–109, 129, 130 | 77 | 4512 MI_MODE simultaneous clear and set. Combined register histories exceed the isolated checks. |
| MMIO 116–118 | 21 | 4808 SI address progression and word alignment. Shifted transfer data remain separate from register evidence. |
| MMIO 126–128, 131 | 29 | 4510 AI_STATUS constants. FIFO behavior and unmasked bits exceed the promoted mask. |
| RSP 05, 07–13, 34–37 | 58 | 4500 BREAK interrupts, 4501 branch retention and later 4600 single-step BROKE and halt delays. The full control sequences were not independently adjudicated here. |

See the [Wave 3 source changes](../lw_sw_witness/wave3-silicon-tier1-mut.patch)
for 4600 and 4808. Agreement with a correction family does not establish
silicon equivalence for each row. No genuine regression is established by
the peer comparison alone. Zero regressions remain unverified. The VNULL
silicon override and the separate 72 promoted checks are unchanged.

## SHA-256 identities

| Object | Digest |
|---|---|
| Console source tree | `c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372` |
| Candidate runner | `e26d14359d58204895aadee6f15b5d6cb0b7f4a5c9316ca4d90fde4069f45f76` |
| Historical runner recorded in sweeps | `3cbb87577ed9d6f38be84b4d9ac401a1b0050e8605cbf43495aa94b2c93b969d` |
| Archived plan | `4df673db38f230cee86cd3066ad381f615edbfc50259196e5dbfaa204424c0d2` |
| Archived receipt | `5a1b698c72791451140bffe379fd9c566f3102ad6e3de225be333acfa7769fc7` |
| Archived changes CSV | `2636cb810cfdc9880093714ff95f209da3945d5d940e1b9c0043b2a2dc03dceb` |
| Fresh plan | `e5b0f62bfe2491aa45d7784bc5b8bb380280bbbe869fcd28f06107cf50102fa3` |
| Fresh receipt | `220e5db898d1113cc7e9d10a8db0f8e98bca5e6f62255cd75e8d28dc4b775c53` |
| Both normalized candidate inventories | `4498b0a12e7476eb9ac27f2c10ee4a4f21228344a8d196a2bb55a5ecc1dc933b` |

Receipt hashes include timestamps and private log hashes. Replays can
compare the normalized inventory and the archived changes CSV directly.
