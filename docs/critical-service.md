# Where the model's 60-clock observer difference comes from

In the [paired benchmark](critical-pair.md) the silent image gave a
first conflict sum 60 below the normal image in timed software. The
[service calculation](../tools/external_suites/critical_service.py)
reproduces all 48 visit sums, including the six differences.

## Prediction from the existing code

The [pipeline model](../crates/n64/src/pipeline.rt) advances a service
counter by 40 on each D-cache line fill. When this crosses 1,500 it
charges another 60 clocks, which do not themselves advance the service
counter. These constants are UNPINNED. After warmup the clean conflict
loop fills twice, once on the prime and once on the request. Only the
request is inside the measured interval. Assume hot code and no
additional service operations between primes. Starting with phase r,
the request incurs the extra charge exactly when
`((r + 40) mod 1500) + 40 ≥ 1500`. Advance r by 80 modulo 1,500.

Over 2,048 iterations, all 1,500 possible starting phases give the
following finite set of software predictions. These counts enumerate
states. They provide no probability distribution over starts.

| Extra charges inside interval | Starting phases | Unpadded sum | Padded sum |
|---|---:|---:|---:|
| 54 | 660 | 103,592 | 105,640 |
| 55 | 760 | 103,652 | 105,700 |
| 56 | 80 | 103,712 | 105,760 |

The base sum is 2,048 times nine clocks, or ten with padding, plus
2,048 times 40 for the misses. Hot references omit all fill charges.
The [host trace](validation/critical-pair-service.csv) reads the model
immediately before the first measured prime at PC 0x80000dc0 with
register t0 equal to 2,048. Both offsets and all three families gave
the same starting values for each condition.

| Layout | Normal 2011 | Normal 2015 | Silent 2011 | Silent 2015 |
|---|---:|---:|---:|---:|
| Hot | 836 | 986 | 164 | 268 |
| Conflict | 76 | 86 | 904 | 868 |
| Conflict charges | 55 | 55 | 54 | 55 |

This accounts for the software difference conditional on the observed
starting state. It does not determine what set the initial phase, or
measure how a retail console schedules refresh. A hardware sum outside
the predicted set blocks exact timing agreement even if relative
offsets look similar.

## Reproduction

Use the [paired inventory](validation/critical-pair.csv), I_boot warm
primer, NTSC 8 MiB, no controller input, a 50 million step cap per
phase and 92 ordered records. No new axioms. Two fresh-nonce runs
agreed on all retained fields. Absolute step and cycle counts varied.
The host hook preserves the [unmodified samples](validation/critical-pair-timed.jsonl)
and observer differences. The recorded instrumented runner had SHA-256
`cc18c591ddca1384932589588284b20ca46394e9b1e8f573d4d392ef9a162ce8`.

First check the published observations without rebuilding. For new
traces use an empty working directory, Rattle preview.3 at
`5e4eded2ac5599c3f13a62d70219694c4853e85e` and the paired images.

```sh
set -eu
s=tools/external_suites
v=docs/validation
python3 -B "$s/critical_service.py" "$v/critical-pair-service.csv" --hardware "$v/critical-pair-observations.csv"
d=$(mktemp -d)
git archive 2e87a0d | tar xf - -C "$d"
(cd "$d" && git apply tools/external_suites/warm-entry.patch && git apply "$OLDPWD/$s/critical-service.patch")
(cd "$d/tools/nemu64_runner" && cargo-rattle build --release --offline -j 1)
python3 -B "$s/observe_service.py" "$d/tools/nemu64_runner/target/release/nemu64_runner" \
  "$IMAGES" "$v/critical-pair-timed.jsonl" "$d/trace"
cmp "$d/trace/service.csv" "$v/critical-pair-service.csv"
```
