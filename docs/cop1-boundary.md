# Eight COP1 disagreements checked on hardware

All eight distinct input lines behind the [2,930 software reference
differences](mask-streams.md) produced the model's value on this console.
They include both multiplication orders and six conversion inputs.
The fixed software reference still disagrees. Its release check still
fails and no expected value has been changed.

The [packet table](validation/cop1-boundary.csv) contains every input,
each ROM SHA-256, both emulator outputs and three warm trials. For all
160 packets, the result, exception count, FCSR, first exception Cause
and EPC agreed across all five columns of observations. This leaves zero
unresolved differences on these fields within the tested domain.

## Discriminating observations

* At input `c1e0000000000001`, CVT.W.D in modes 0, 1 and 2 wrote
  `80000000`. ROUND.W.D, TRUNC.W.D and CEIL.W.D also did so in every
  ambient mode. The measured FCSR was the initial value OR `1004`.
  The operand is −2³¹ − 2⁻²¹. These outputs agree with testing the signed
  range after rounding. The C reference returns its sentinel before rounding.
* In mode 3, CVT.W.D on the same operand left `deadbeef` in the destination
  and raised one exception at the instruction site `800006ac`. FCSR was
  `01020003`, Cause `0000003c`. The exact −2³¹ control converted without
  an exception. These observations distinguish a trap from a stored
  sentinel or a skipped measurement.
* With nearest-even rounding and FS set, multiplying `8010000000000000`
  by `3fefffffffffffff` in either order produced negative zero and FCSR
  `0100300c`. Replacing the second factor with one preserved the minimum
  normal value. The result at the boundary agrees with a full-precision
  tininess test before denormal rounding.

## Scope and replay

I_boot, warm IPL3, NTSC, 8 MiB Expansion Pak, no controller inputs.
Each ROM executes 32 independent packets with four telemetry records
each. Hardware horizon k is 128 final records within a three-second
observation window. CPU steps on silicon were not counted. Software
uses at most 50 million steps per primer and per re-entry. Reset classes
are never pooled. The warm entry approximation, timing, boot status
setup (CU1 and FR set), and exception recovery code are assumptions.
No proof axioms are added. The captures do not determine behavior on
other machines, cold starts, enabled traps or other operands.

The console used a host nonce with readback, increasing record sequences,
dual 24 KiB captures and offline stale-nonce rejection. The reducer
cross-checks the raw final records against the manifest and JSON rows.
Capture directories are private. The [probe builder](../tests/hw_probes/cop1_boundary.py)
checks emitted words and packet order. The five images share the screen
tag CVTWD and are distinguished by SHA-256.

Use a disposable checkout of `eddb5f6` for the experimental runner with
the [warm entry patch](../tools/external_suites/warm-entry.patch).
The measured runner SHA-256 was
`6f7425296aaef5dd1e301375ae70b030bd6308f305fa3381ad67318f2273d8ed`.
From the current tree, use a matching owner-supplied two-stage libdragon
image, a fresh output directory and captures named PROFILE-1 through
PROFILE-3. The final test command checks the published table offline.

```sh
python3 tests/hw_probes/cop1_boundary.py --ipl3 "$BOOT" --out "$IMAGES"
python3 tools/external_suites/cop1_capture.py "$CAPTURES" "$IMAGES" "$WARM" > observations.csv
cmp observations.csv docs/validation/cop1-boundary.csv
python3 -B -m unittest discover -s tools/external_suites -p test_cop1_capture.py
```
