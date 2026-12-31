# Offline completion regression

Run `make completion-regression` from the repository root to test the
additional completion tools. Use a Linux Git checkout, GNU Make, Bash,
Git with `rev-parse --path-format=absolute` support and Python 3.10+
with its standard library. Use an executable
temporary directory outside the checkout (`TMPDIR`). The capacity tests
set and restore Linux CPU affinity. Several tests run temporary Python
or shell programs that emit synthetic data. No compilation, ROM library,
private receipts, hardware, network or services are required.

The command tests the renderer comparators, commercial input and scoring
tools, startup and stall receipts, save and SP diagnostics, reference
inventory, replay library and restore checks. It prints exclusions before
running a separate interpreter per tool. Exporting a runner or data path
does not opt a test into this command. Child suites receive only `PATH`,
`LANG` and `TMPDIR` when set.

The [suite list](../tools/completion_regression/run.py) names each reviewed
module. Update it when adding a tool or changing top-level `test*.py` files
in the listed offline directories. Unexpected files in those directories
fail before discovery. A missing or empty required module, stale exclusion,
import error, failed test or skip fails the command. Later tools remain
unrun after a failure.

## Other checks

- `make completion-tests` tests the release checker itself.
- `make evidence-check` includes those tests plus the recorded evidence,
  proof mutation, historical witness and timing suites.
- `make runner-tests` builds the ROM runner for capture tests.

These commands keep their existing scope. Passing offline tests provides
no release verdict, proof replay, hardware comparison or library score.
See [completion criteria](completion.md).

## Opt-in suites

Run each applicable command separately from the repository root. Confirm
that the command reports tests run and zero skips. Keep private inputs,
outputs and temporary copies outside Git.

With Python 3.11+ and NumPy installed, run the three synthetic trace suites.
The list trace tests use `contextlib.chdir`.

```sh
python3 -B -m unittest discover -s tools/list_trace -v
python3 -B -m unittest discover -s tools/startup_order -v
python3 -B -m unittest discover -s tools/wait_trace -v
```

On Python 3.10 the command lists `test_vi_oracle` separately because it uses
`hashlib.file_digest`. Python 3.11+ includes it automatically. To run it
alone with that interpreter, use
`python3 -B -m unittest discover -s tools/renderer_diff -p test_vi_oracle.py -v`.

For the following synthetic tests export absolute paths to trusted local
executables prepared per the linked instructions. Each command assumes its
own listed variables are set. No commercial images are needed.

| Additional checks | Required executables | Verification command |
|---|---|---|
| BootTrace class | [BOOT_TRACE](../tools/boot_trace/README.md) | `python3 -B -m unittest discover -s tools/boot_trace -v` |
| SaveTrace mixed PI transfer | [SAVE_TRACE_RUNNER](../tools/save_trace/README.md) | `python3 -B -m unittest discover -s tools/save_trace -v` |
| C1 monitor and capture | [ROM_RUNNER](../tools/rom_runner/C1.md) plus C1_DEFAULT, C1_ZEROS and C1_ABSENT for all SRAM branches | `python3 -B -m unittest discover -s tools/rom_runner -v` |
| Late observer | [LATE_RUNNER and FOCUS_RUNNER](../tools/late_progress/README.md) | `python3 -B -m unittest discover -s tools/late_progress -p test_observer.py -v` |

The [late receipt tests](../tools/late_progress/README.md) read private
records. Only with authorized copies, export `PANEL` for the original C1
panel, `LATE_LOGS` for ordinary logs and `LATE_EXTRA` for sensitivity logs.
Run `python3 -B -m unittest discover -s tools/late_progress -p test_receipt.py -v`.
