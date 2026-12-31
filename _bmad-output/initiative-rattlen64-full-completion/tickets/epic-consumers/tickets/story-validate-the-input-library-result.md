---
title: "Validate the input library"
ticket: 1
status: built
interactive: false
review: "none"
baseline_revision: "0091d7af6ed1d68b3e07af519871b87e374ed70a"
---

# D1 input validation

At 2026-12-31T13:53:46Z the isolated gameReplays validator accepted all 101 historical files. No additions, missing entries, repeated identities or changed historical digests. The private receipt keys files by ID and format. Each row contains the file and stream SHA-256, controller metadata, recorded cartridge identifier, unique matching ROM SHA-256 if available, and playback disposition.

| Format | Files | Matched, playback unrun | Playback blocked |
|---|---:|---:|---:|
| BK2 | 51 | 35 | 16 |
| M64 | 46 | 33 | 13 |
| N64R | 2 | 2 | 0 |
| PAD | 2 | 2 | 0 |
| Total | 101 | 72 | 29 |

The 72 files map to 65 distinct ROMs. The 29 blocked files have no matching authorized revision. For example, `banjo_kazooie_pub3260.bk2` has no SHA-1 match. The join uses the recorded BK2 SHA-1, M64 CRC1 plus country and revision, or N64R SHA-256. It binds a PAD to the paired N64R only after full P1 byte equality. A missing or ambiguous identifier blocks playback. The catalog check recomputes all 317 authorized ROM hashes. Controller flags alone cannot establish multiplayer polling order.

Ruling: Compare the first 4,398 P1 samples and all 6,394 P1 samples of the archived Dam Agent N64R and PAD pair - the historical 4,398 figure counts mission ticks - this checks extraction only and cannot establish elapsed mission time. The separate M64 control uses the single-player Yoshi movie and checks all 38,169 declared samples. Cutting one byte inside the declared data rejects the stream even though the original file contains trailing bytes.

## Additional BK2 control

Before the fix, the missing SHA-1 fixture raised ValueError and stopped the inventory. The new test now passes. The validator still rejects duplicate fields and malformed values. In a separate disposable copy, upstream indexing and validation accepted 102 files including a synthetic BK2 with no SHA-1. The inventory retained all 102 rows. The extra row preserved P1, one frame and the stream digest. Its ROM was null and playback was blocked. The synthetic file is excluded from the 101-file receipt.

## Verification & AC Proof

| ID | Implementation (file:line) | Executed Test / Command | Observed Result |
|---|---|---|---|
| E06-REQ-01 | tools/replay_library/validate.py:147 | D1 build and verify below | 101/101 historical file identities and stream digests reproduced |
| E06-REQ-02 | tools/replay_library/validate.py:137 | D1 join, test_revision_and_ambiguity | 29 blocked, wrong and ambiguous revisions rejected |
| E06-REQ-03 | tools/replay_library/validate.py:196 | Independent join | 72 matched files, 29 mismatched, 0 discrepancies between joins |
| OKR-6 | tools/replay_library/validate.py:217 | D1 input receipt | Inputs only. Playback and restore NOT VERIFIED |
| INV-1 | tools/replay_library/validate.py:196 | Compare index hashes and sibling pins before and after | Unchanged, private archives only, software only |
| INV-2 | tools/replay_library/validate.py:32 | git diff --cached --check and make source-check | 2,119 indexed files, zero rejections, 5/5 policy tests. Core unchanged |
| INV-3 | tools/replay_library/validate.py:53 | Separate historical manifest and raw payload join | 101 exact IDs in consumer input mode, no hardware score |
| INV-4 | tools/replay_library/validate.py:224 | --verify and altered source digest | Identical regenerated receipt, altered copy rejected |
| INV-5 | tools/replay_library/test_validate.py:79 | Remove one stream from a report copy, restore original | Rejected omission, original reverified, release open |
| P1 extraction | tools/replay_library/validate.py:174 | N64R versus PAD and scripts/m64_to_pad.py | Both Dam comparisons exact, M64 extraction exact |
| Truncated stream | tools/replay_library/validate.py:190 | scripts/m64_to_pad.py short.m64 bad.pad | Exit 1, truncated input diagnostic, no output |

## Reproduction

Use a disposable index with the two tool files added to the baseline. Exclude this result from the source and diff hashes. Set TMPDIR and RECEIPT to private scratch space and a new file outside Git. Set LIBRARY to the trusted local gameReplays repository, ROMS to the authorized image directory and CATALOG to the pinned private JSON inventory. The validator extracts a temporary Git archive and runs `python3 scripts/validate.py` inside it. The private path lookup read only the ROM_DIR literal from the pinned fleet script AST. No fleet code ran.

```sh
python3 -B -m unittest discover -s tools/replay_library
make source-check
python3 -B tools/replay_library/validate.py "$LIBRARY" "$ROMS" "$CATALOG" "$RECEIPT"
python3 -B tools/replay_library/validate.py "$LIBRARY" "$ROMS" "$CATALOG" "$RECEIPT" --verify
```

Both runs exited 0. All 6 library tests passed. An independent read of the historical manifest, raw inputs, ROM hashes and headers reproduced all 101 joins. No failed or skipped input tests. Playback remains blocked for 29 and unrun for 72. No emulator, proof suite, hardware or synchronization run. D1 remains open. Rebuild the receipt on the integrated candidate with the commands above. Story 6.2 requires story 5.2 before consumer sign-off.

## Provenance

The candidate tree is `e5850aac3b2fdb9b2c942b2065cc63cb4801deb2`. The source hash covers indexed mode, space, path, NUL and binary file SHA-256 in index order. The unchanged gameReplays pin is `de755822f672f135eb981ed6dadb98803fa4103e`. The unchanged trueN64 pin is `144697b830358e4594532036b0e49dca9452e10d`. Python 3.12.3, jsonschema 4.26.0, Git 2.53.0. All digests below use SHA-256.

| Artifact | Digest |
|---|---|
| Candidate source | `3c38477f9db84d16a247d8171cbe9c14f85039d226d0a7894f274a5531a669b1` |
| git diff --cached --binary | `3e7f359abb7ec7991fd4b3882dbca177dcff3f9c135104d7546b3e91a6674f3f` |
| Console crates | `1c08085853e1add7e1e6c35656b979d41cf30932fa3458acdc1b1c6ea5c6e989` |
| Worker index before and after | `19cce7abd3368affcf27aa5d251886fdb7af7d2625d3062eb236f4cfb8b5e730` |
| gameReplays index before and after | `84dfb716de4939bc80c3099451b58f1d8337ea3d85c07f77a724fe6087b00070` |
| Python | `e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f` |
| Git | `d568b97d259381d6dc350a67339e62f1043b8136a08783e1a956e0b80907aac7` |
| gameReplays archive | `10aad847f68d81177e3ff06996b4b511cf437ea41a42d761d5b6bc053120fc65` |
| Current and historical N64 manifest | `4fd2d7526b356c879372ba3d0c6a352801c4cb4a6d061b6a58c24bc8684c9df5` |
| scripts/validate.py | `7c950982dac23a1b5b0087172d8a7e1235ef1876ab6cf8a7868e309ca0d31052` |
| scripts/m64_to_pad.py | `214151adb671b8dd05635b25598b099a01bcc87eb3779f78cb2f7aef26796c5f` |
| Authorized catalog | `c144284865c824bc2853382ec22f88e16edf2d7ebb0fb52ae13333f96c71afcd` |
| Fleet source | `421740032f5ac2a12a2e56125f536a4b9c1b4536c07c4aa6c04d163429f4cb6f` |
| Dam P1 prefix | `d000a710b62d427849c1d53121fba7f5624d15eb433f466267f9891d0c837ee8` |
| Dam P1 full | `1c23bd3be61b71d9dafb726c7755e9908d6088f0283991f6e7d3e7b09fef49a7` |
| M64 P1 | `4914a7b5c15daba6a609c621b58539ac664ba4fe38ab268a442c38914149bfbc` |
| Truncation stderr | `d95c8c30c42e6fb67dc2653a3030637b54abd523d3cb3283524ae85ef6691c4a` |
| Upstream validator stdout | `0d480c80fb292aa19353416c902a774b39b6478a3100825c19fd2ae9d0d2c3d5` |
| Build and recheck logs | `031b518c33d9bacf151c6c38d7377f1ac8217f71dcd7e18b4735f3a98765dd79` |
| Missing SHA-1 failing test log before fix | `e66e906c407a0c03275ba7e90bb0a6d5ab8d09b07230e0c02740b1dc525fd908` |
| Supplemental 102-file control log | `137417b2c368ab6e67e1603955551fd75d08e87762d0380d3c7085021925d3ae` |
| Library tests | `065c7d15facfd20f14fb9182747be315f3349fa1d5e1a0e966047509f4bfa9b1` |
| Source policy log | `915c086934aedddc9087bdcc000c1c6dc26eeda4d1fa0187b6f7019ea4297e69` |
| Independent join | `cae6759b4f1ee563a6db6540dbc1c465ec620f1ae89bf8a52c217054de879c6e` |
| Independent control log | `fa6991cbde4291ca5b2428de6c95602e1d1cb15984fdff864b7d820dddc69c68` |
| Private per-stream receipt | `9c1e4e0f280a9c3837aae13a1e7059e50518bf4b68abb30a087b158ed9f95a94` |
