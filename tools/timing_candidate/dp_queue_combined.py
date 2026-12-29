"""Negative controls for the occupied markers through backpressure proof overlays."""
from contextlib import contextmanager
from pathlib import Path

import dp_device_contracts as runner

HERE = Path(__file__).resolve().parent
TREE = "8c9c1d8e7a307bf0bb6b554cc43e091acfed5fa4c3ca990e341c205efd3dc8d0"
WAIT = "51e3c8e4c18f63c3e0b6c4c01c7f88b1ae0f785b1e92b10878ff3a0ed6241341"
CLASSIFIER = "kind == 0x27 || kind == 0x29"
ISSUE = "if n64.rdp_tick_div < batch.wrapping_mul(2) { return; }"
RETIRE = "    let prior = n64.dp_depth;\n    retire_sync(n64);"
FAULTS = {
    "miss-full": ("is_sync",CLASSIFIER,"kind == 0x27"),
    "miss-pipe": ("is_sync",CLASSIFIER,"kind == 0x29"),
    "late-issue": ("fetch_sync",ISSUE,ISSUE.replace("mul(2)","mul(3)")),
    "early-charge": ("tick_rdp",RETIRE,RETIRE.replace("    retire_sync(n64);",
        "    if prior == 26 && n64.dp_age == 41 { n64.rdp_tick_div = n64.rdp_tick_div ^ 1; } retire_sync(n64);")),
}


@contextmanager
def configured():
    old = runner.TREE,runner.FAULTS
    try:
        runner.TREE,runner.FAULTS = TREE,FAULTS
        yield
    finally:
        runner.TREE,runner.FAULTS = old


if __name__ == "__main__":
    with configured():
        runner.main()
