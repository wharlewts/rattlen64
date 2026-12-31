---
title: "Verify transfers and flipped rectangles"
ticket: 3
interactive: false
review: "none"
status: built
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# Texture transfers and flipped rectangles

The [receipt](../../../../../docs/validation/seeded-transfers.json) records the default XBUS submissions, initial buffers, command identities and expected and actual full-memory hashes. All 84 independent TMEM comparisons and both rectangle comparisons passed. The wrap and sync controls are separate. The [eight earlier draws](story-lock-copy-and-one-cycle-results-result.md) and 20 fill controls still pass.

## Verification & AC Proof

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E01-REQ-07 | tools/renderer_diff/transfers.py:40 | loads.py, transfers.py and direct runner | Tile 8, 16, 32, block 8, 16, 32 and TLUT 16 each matched 12/12. All 4194304 source bytes remained unchanged for every case. Each 32-byte stream reached END with one SyncFull. |
| E01-REQ-08 | tools/renderer_diff/transfers.py:78 | test_transfers.py:15 and exchanged real outputs | Both wrong directions failed at pixel (1,0), byte 1048577. For opcode 0x25 the first span expected 396b9c and received 101821. For 0x24 the values reversed. Nine bytes differed in each direction. |
| E01-REQ-09 | tools/renderer_diff/transfers.py:98 | transfers.py --check | 84 unique transfers and two 72-byte one-cycle streams. For 0x24 the horizontal bytes were 08101821 and vertical bytes 08396b. For 0x25 they were 08396b9c and 081018. Both preserved TMEM and all RDRAM outside 12 pixels. |
| Boundary and sync | tools/renderer_diff/transfers.py:51 | transfers.py | The separate LoadTile at word 511 wrote bytes 00–07 at 4088 and 08–0f at 0, preserving 4080 sentinel bytes. SyncLoad preceded the transfer. SyncFull count was one at END 40. The separate rectangle sync-only control preserved both seeds. |
| INV-1 | tools/renderer_diff/flip_oracle.cpp:71 | local Vulkan and CPU captures, git diff --cached --binary, sha256sum | Empty worker index diff before and after. trueN64 HEAD remained 144697b830358e4594532036b0e49dca9452e10d and core/PIN.json remained b63d3b8390a8008a3656ebd0530a2f8b22d2bd55e1b680bc4298964d83394f3a. |
| INV-2 | tools/renderer_diff/transfers.py:30 | git diff HEAD -- crates and independent tree hash | No core changes. Console SHA-256 remained 1c08085853e1add7e1e6c35656b979d41cf30932fa3458acdc1b1c6ea5c6e989. |
| INV-3 | tools/renderer_diff/transfers.py:100 | draws.replay, test_transfers.py:79 and direct replay | Exact comparison with the previous draw receipt passed. Duplicate transfer and rectangle rows failed. Each transfer matched its named raw capture. |
| INV-4 | tools/renderer_diff/transfers.py:30 | independent source and raw-file checks, transfers.py --check | Rehashed console, tools, runner, commands and outputs. Compared each raw 4096-byte capture and both full rectangle images byte for byte with direct CLI output. All-zero crates digest in a receipt copy failed with exit 1. |
| INV-5 | tools/renderer_diff/transfers.py:117 | transfers.py --check | Removing transfers[0] from a disposable copy returned 1. The untouched file returned 0 again. |
| OKR-1 | tools/renderer_diff/flip_oracle.cpp:64 | transfers.py and capture | ParaLLEl-RDP and Angrylion agreed on both rectangles. R1 fill 20/20, copy 4/4, one-cycle 4/4 and transfers 84/84. Breadth remains open. |

Ruling: Use two 4×3 one-cycle rectangles with RGBA5551 input and an 8-bit framebuffer at pitch eight - only the opcode differs and the two gradients are distinct - the pair says nothing about copy-cycle flips. The 4×4 source encodes 1 + x + 6y in each five-bit channel. The external probe uses little-endian host words. The Python vectors store logical bytes. Both original 72-byte streams, both images and both logical texture buffers matched the compact reconstruction exactly.

## Reproduce

Use Python 3.12.3, the [qualified runner](story-reproduce-seeded-replay-on-a-compliant-build-result.md), a private TMPDIR and the original Wave 9 CASES folder. Use the original draw receipt with SHA-256 804e00c211b10231b21df14c7f920e01b4a9a4afb280e2389f73e1579663012f. The verifier pins that file, the earlier qualification and the runner. Changes require separate qualification.

```sh
python3 -B -m unittest discover -s tools/renderer_diff
python3 -B tools/renderer_diff/loads.py "$runner"
python3 -B tools/renderer_diff/transfers.py "$runner" "$CASES" --check docs/validation/seeded-transfers.json
```

The original 84 captures came from captureloads.py SHA-256 ee99fc39af39eca8f34a637378838614298beac092f68f109f002d2912c95035 and the retained capture binary hashes to 433109250f924de8527b4f540090705369d016f06242e6f7b2305d1d154d7a91. All seven retained logs show PASSED. The independent check appended 2900000000000000 to each raw .dpc and compared .tmem and unchanged RAM directly. Put --report immediately after the output name, before --init-rdram and --init-tmem.

For new rectangle captures use the pinned Wave 9 Ninja build with ParaLLEl-RDP 1cecd042b2619bc505c12bfdc713808386f2b54d, Angrylion 31bdb1f0a79dd726017a38432540c6b5db0fa117 and Granite cf71dee71fb00110749a9a3fcbd87b0297e49b6a. The local run used GCC 15.2.0 and the NVIDIA Vulkan driver. Set BUILD to the trusted build directory and OUT to a new empty directory. The following reuses the existing compile and link commands with isolated output paths. The oracle returns failure on any disagreement and exports decimal 36 and 37 files on success.

```sh
TMPDIR="$OUT" XDG_CACHE_HOME="$OUT" python3 -B - "$BUILD" "$OUT" <<'PY'
from pathlib import Path
import shlex, subprocess, sys
build, out = (Path(arg).resolve() for arg in sys.argv[1:])
commands = subprocess.check_output(['ninja', '-t', 'commands', 'n64-rdp-capture'],
                                   cwd=build, text=True).splitlines()
src = str(build.parent / 'generated/capture.cpp')
compile = next(line for line in commands if line.endswith(src))
link = next(line for line in commands if ' -o n64-rdp-capture ' in line)
obj = shlex.split(compile)[-3]
for line in (compile, link):
    line = line.replace(obj, str(out / 'main.o'))
    line = line.replace(src, str(Path('tools/renderer_diff/flip_oracle.cpp').resolve()))
    line = line.replace('CMakeFiles/n64-rdp-capture.dir/link.d', str(out / 'link.d'))
    line = line.replace(' -o n64-rdp-capture ', ' -o ' + str(out / 'capture') + ' ')
    subprocess.run(line, shell=True, cwd=build, check=True)
subprocess.run([out / 'capture'], cwd=out, check=True)
PY
```

| SHA-256 scope | Value |
|---|---|
| Qualified runner | 1aa4f00c3209db8309646cb00ec14d2b3313074c936ec8d9003a4705a20d3b91 |
| Rectangle oracle executable | bb536892c16b467bdfd85708aaac3c114e688284a3aec21cb7c3ca5386068176 |
| Rectangle oracle source | 9fafc5b6537625864772857f4f913c6c4eb2602beb0f497aa94499b44e0c9752 |
| Transfer receipt | d46b79910ee9bf6d85dd3c0ea23d2b7ecabdc3f70294ca51f6cd047dd11eefbf |

**Next dependency.** [Story 1.4](story-resolve-expanded-sampling-mismatches.md) can use transfers.vector(0x24) and transfers.vector(0x25) with transfers.SEED and transfers.TEXTURE to check axis handling before scoring the expanded panel. Keep them separate from the original 72 identities.

**Passed.** Renderer tests 19/19, both live receipt comparisons, independent raw replay, make evidence-check and isolated-index make source-check with five policy tests. Repeating the documented capture in another empty directory reproduced all six files and the executable digest. The expected faults failed closed.

**Recovered.** The first scratch CLI command placed --report last and the runner rejected it. Moving the flag before the seed arguments fixed the invocation. The first evidence check failed during historical patch replay when Git discovered the enclosing worker tree. With GIT_CEILING_DIRECTORIES set to the private TMPDIR, make evidence-check passed all 246 tests and recorded checks. No unresolved failures or blocked checks remain in this panel.

**Skipped.** A fresh runner build would replace the qualified binary. The offline BMad renderer lacked cached Jinja2, so the supplied rendered workflow and local Python ticket CLI were used. **NOT VERIFIED.** Hidden memory, SyncLoad counter visibility, pipeline timing, expanded sampling, fresh proofs, physical hardware and release certification.

## Joint fault correction and candidate identity

On 2026-12-31 at 12:43:26 UTC, test_joint_fault in tools/renderer_diff/test_transfers.py:29 reproduced the E01-REQ-08 failure. Its executable returned the other rectangle image and changed TMEM byte 4095 to 5a. The old path reported only a texture mutation. The corrected rectangle path uses draws.compare_submission to inspect both outputs of the same invocation. Both opcodes now identify pixel (1,0) and the TMEM change. Run the renderer unittest discovery command above for the regression. From 12:43:43 to 12:43:56 UTC all 19 tests, fresh receipt generation and --check passed. The 86 independent raw comparisons passed again. Only transfers_source_sha256 changed in the receipt. The qualified replay and draw controls remain unchanged.

The isolated candidate index starts at baseline_revision and adds the five Story 1.2 files, including its result, and the four Story 1.3 files other than this result. Its Git tree is 6ae825702eb05034bee0d8f88ff329f6cf5d327b. The source digest hashes each git ls-files -z path including its NUL followed by the 32-byte SHA-256 of the file, in index order. The parent-staged worker index diff retained SHA-256 a0b7ee5424f50f7192a331e1ceae53c59941e86c916ed887302db674ee79d447 throughout this correction. The earlier empty-index check covers the original run.

| SHA-256 scope | Value |
|---|---|
| Full candidate source | 2ad871c2fae359f0384eaaf5759889eb52ce3076340f16746625374b45f89862 |
| Candidate git diff --cached --binary | 6028a9a066c01cc8af1085fdff89aa1e583f35f338ba59a3b8ccade63ef5efbb |
| Oracle build and run, build2.log | 1f7f8ae910c69473cfe5a1c9ea2b1cef0cc7a6b069fe389e40598e80e78400cb |
| Repeated capture, reproduce.log | 79422c3bd42583f632b7d65543c3e44c2660096ee116d1f8427613f2ed275543 |
| Original failure, joint-red.log | 8634dedd14740021614a667c0d69ffb659029223248f1d034ebe075dfcb5477e |
| Corrected test, joint-green.log | b6cbec792e1e42b5b6145e501e0330e5580ef5e9339e2250396d328c0ff58b39 |
| Renderer tests and live receipt check, joint-check.log | 0329bd5c92db163ab79855710edcc1b7f6c53beb02955a88b2f47d7980a154ad |
| Independent raw replay, direct.log | 00e9b4b46f704aaf9d2f6471e6e67f0c1ea81c8f999c955561284048687b107f |
| Initial evidence check after scratch isolation, evidence2.log | abbd74e073a5ed8a2444a82aaaf6b18dbb1a2603bd23de811cc26e53796dcf47 |
