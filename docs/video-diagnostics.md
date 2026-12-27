# Video captures at specified fields

The [external suite](pipeline-validation.md) compares frames at fixed
step limits. Three moving scenes fail at those limits. A separate
[sequence check](../tools/external_suites/vi_sequence.py) passed
**13 of 13** predetermined field captures. The two tests answer
different questions. The suite compares to one screenshot. The
sequence check verifies the guest's counter and DMA source data over
time, while still recording the exact screenshot differences.

All runs used the [pinned ROM and PNG hashes](validation/external.csv),
cold post-IPL3 `I_boot`, NTSC, 8 MiB, no controller input and no warm
reset. Runner SHA-256 was
`4f04a6363183baff0e7181d57b161ded22e31ce0f3ce8764bf2528e6912515f4`.
PClock, DMA and video timing remain UNPINNED. No new axioms, hardware
runs or changes to the suite scoring were involved.

## Reproduction

Use the local manifest and built runner described in the
[external suite instructions](../tools/external_suites/README.md).

```sh
runner=tools/rom_runner/target/release/rom_runner
manifest=tools/external_suites/suite_manifest.json
python3 tools/external_suites/vi_sequence.py --manifest "$manifest" \
  --runner "$runner" --workers 4 > /tmp/vi-sequence.json
python3 tools/external_suites/display_control.py --manifest "$manifest" \
  --runner "$runner" > /tmp/display-control.json
```

## Counter and DMA sequence

The sequence check uses the pipeline with an 800 million step bound
per capture. Every field starts from a fresh boot. The check verifies
the field number, live origin, final frame size and all pixels.
The [raw counts](validation/vi-sequence.csv) include the original PNG
difference for each field.

- InterruptVI increments an eight-digit hexadecimal counter every 60
  vertical interrupts. The PNG shows 8. The check renders the expected
  digits from the ROM font on the reference background. Fields 59, 60,
  479, 480 and 481 showed 0, 1, 7, 8 and 8. Fields 480 and 481 matched
  every one of the 76,800 PNG pixels.
- Both DMA demos advance the origin by one row per field. Fields 239,
  240, 241 and 242 started at rows 238, 239, 0 and 1. In both formats
  each 320×240 view matched all 307,200 RGBA bytes decoded from the
  corresponding source rows at cart offset 4,400. The 32-bit image
  matched the PNG exactly at field 241.
- The 16-bit and 32-bit demos share a PNG. The 16-bit source uses
  RGBA5551, expanded by replicating high bits. At 76,697 pixel
  positions the PNG contains a channel outside that expansion's
  32 possible values. At field 241 the 16-bit capture differed in
  76,789 pixels even though its source data matched. The PNG remains
  an unresolved reference for this capture path.

An earlier startup diagnostic used fields 1 through 16, with 400
million steps for fields 1–3 and 800 million for the rest. The 16-bit
view first matched its source at field 4 and the 32-bit view at field
8. This model applies the entire PI transfer at completion. The check
does not establish how partially transferred data would appear on
silicon.

## Display projection control

The [display control](../tools/external_suites/display_control.py)
evaluates all five same-size full-frame PNG pairs in the inventory.
It uses the ordinary limits for each timing mode and keeps all 76,800
reference pixels. The live VI geometry specifies 237 active rows. A
separate projection samples their nearest pixel centers on a 640×480
raster and keeps the even columns and rows. This gives source row
`floor((4*y + 1) * 237 / 960)`. No field, pixel offset or phase search
is performed by the tool.

| Image | Default native | Default projected | Pipeline native | Pipeline projected |
| --- | ---: | ---: | ---: | ---: |
| InterruptVI | 21 | 938 | 14 | 933 |
| Scroll 16-bit | 76,800 | 76,799 | 76,800 | 76,799 |
| Scroll 32-bit | 76,772 | 76,782 | 76,766 | 76,768 |
| RDRAMTest | 138 | 14,103 | 138 | 14,103 |
| RSPXBUSRDP | 816 | 0 | 816 | 0 |

The projection reproduces RSPXBUSRDP, including all four rectangle
boundaries. It worsens three other comparisons. The reference capture
process is unknown, so the original five scores stand.
