# VI capture controls

These tools prepare private, software-only inputs for later evaluation. They do
not run the console core or establish hardware correctness. The SHA-256-pinned
`upstream-inventory.json` lists 24 VI suite names in order. The first 20 use
Angrylion and ParaLLEl. The last four compare ParaLLEl against an analytic ramp.

Use a clean checkout of the pinned ParaLLEl revision and its populated Ninja
build, a local Mesa `libvulkan_lvp.so`, a little-endian Linux host and Python
3.11 or later. Supply trusted local paths in `SOURCE`, `BUILD`, `LAVAPIPE` and
an unused private directory in `OUT`. Keep the output outside the repository,
the upstream checkout and the build. The directory contains private source
copies, raw buffers, local paths, a binary and caches. Allow about 17 MiB per
dual field plus build and cache space.

```sh
python3 -B tools/renderer_diff/vi_capture.py --source "$SOURCE" --build "$BUILD" \
  --lavapipe "$LAVAPIPE" --out "$OUT" --suite aa-none-serrate --fields 2
```

The adapter reads the upstream Ninja commands and runs compilation and linking
in the new directory. It supplies a private Vulkan driver descriptor, home,
temporary directory and caches. The capture requires an llvmpipe log and the
exact suite listing. The default upstream range is 0 through 32. Request a
prefix of 1 through 33 consecutive fields in one process to preserve previous
scanout state. Each analytic suite emits one field. These are capture controls.
The inventory does not prescribe a scoring horizon.

Record the printed receipt digest independently at capture time. To check a
saved capture, supply that digest in `RECEIPT_SHA256`.

```sh
python3 -B tools/renderer_diff/vi_oracle.py "$OUT" "$RECEIPT_SHA256"
python3 -B tools/renderer_diff/vi_oracle.py "$OUT" "$RECEIPT_SHA256" --require-dual-raw
```

The first command checks capture integrity, memory, event order, dimensions and
RGB agreement. It reports differing alpha bytes and nonblack pixels. Upstream
compares RGB only. The second command additionally requires two nonempty,
byte-identical RGBA images on **every** field. It rejects analytic references,
empty output and any alpha disagreement. Equal all-black buffers alone cannot
demonstrate active rendering. A failure of the upstream comparison leaves the
scratch files for diagnosis without a completed receipt.

## Interpretation

- `fields/events.txt` records the reset sequence for the combined driver and
  then the scaled driver. Register numbers are upstream VI register indices.
  Each `field` marker follows its register writes and precedes its two images.
  Serration alternates VCurrentLine starting at zero. Analytic cases emit line
  latches and optional crop margins and do not explicitly program VCurrentLine.
- Each numbered `.ram` file holds the full pre-scanout 4 MiB in raw host
  word order. Use index XOR 3 for console byte order. Hidden bytes stay in
  driver order. The adapter bounds hidden writes to ParaLLEl's 2 MiB while
  retaining the entire 4 MiB Angrylion draw sequence. The verifier reproduces
  the MT19937 stream from seed 1337, including the extra hidden draws and
  randomized register words. The VI adapter keeps this bounds check separate
  because the frozen RDP observer also installs RDP-only command hooks and its
  source digest binds existing receipts. Analytic cases use the deterministic
  framebuffer ramp and initial hidden contents.
- `.rgba` files retain all four bytes per pixel in row order. The analytic
  reference uses a separate integer reconstruction of the red ramp, including
  blanking, upscaling and cropping. It never counts as a second renderer.
- Receipts bind both entry points and their local Python dependencies, including
  indirect imports. A helper change requires fresh capture. Receipts also bind
  generated source, binary, linked library, driver,
  transcript and buffer hashes. Offline verification rereads local artifacts
  and checks the saved build identities against the externally retained receipt.
  It cannot recover provenance for prebuilt libraries or certify that two
  renderers making the same mistake produced correct pixels.
