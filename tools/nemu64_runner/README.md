# Base suite regression

Run from this directory with Python 3 and cargo-rattle. Supply a local base ROM built from [nemu64-test at 2084333b](https://github.com/thelemmy/nemu64-test/tree/2084333b19399632d9f33a734b3c053392d60b65) using the default features. The runner check requires the exact image below. A different build needs a separate baseline.

```sh
python3 -m unittest test_check_base
cargo-rattle build --release
python3 check_base.py /path/to/nemu64-test.z64 > base.log
```

At revision 17f20e8 two runs reported 0 failures in 4,742 cases and exited through EMUX after 350,776,672 steps. The check requires the expected base summary, 32 distinct MI Repeat registrations, no individual failure messages and a single normal exit. The runner alone may exit normally after a failed assertion.

| Input | Value |
| --- | --- |
| ROM SHA-256 | `1cb29b9b005fe940305f37295bb0153dbf44b3a2805a2a2fa1253fba82abb314` |
| Tested runner SHA-256 | `f4b421dc6fcdde234f5f85901411101633672950eee8f7ef2dda237545d34472` |
| Initial state | I_boot, IPL3, 8 MiB, default controller state, no replay |
| Limits | 500,000,000 steps and 150 seconds |

This is a bounded emulator regression. Zero base cases remain unresolved in those runs assuming the suite and runner report correctly. Timing, stress, optional quirks and physical hardware remain outside this result. There is no formal proof or added axiom.
