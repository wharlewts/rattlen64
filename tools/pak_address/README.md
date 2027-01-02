# Controller Pak address classifier

Run from the repository root with the local Rattle proof kit and Python 3.10+.
Choose a fresh output directory outside the repository.

```sh
bash tools/pak_address/verify.sh /absolute/path/to/new-output
```

The standalone total library accepts the two wire bytes as a big-endian
16-bit word. Its two postconditions cover both Boolean results against the
existing PIF CRC-5 recurrence. The helper reuses the production CRC primitive.
The host enumeration loop and CSV I/O are outside the total library.

The script proves the program offline with caches disabled and runs the
resulting executable. The CSV columns are the wire word, computed check bits
and acceptance flag in decimal. Python checks all 65,536 ordered rows by
polynomial long division using x⁵ + x⁴ + x² + 1. It computes the expected
check bits from the aligned block and checks for zero residue on the whole
word. Each of 2,048 blocks must have exactly one accepted code.

A private copy then drops bit 4 from the comparison mask while retaining
the original contracts. Both enumeration and proof must reject this mutant.

This checks address encoding only. It establishes no console response to
malformed commands, device presence, writable range, data CRC or silicon
agreement. The tool does not change the PIF handler or workspace membership.
