"""Focused negative controls for the DP queue MMIO and empty-age overlay."""
from contextlib import contextmanager
from pathlib import Path
import re

import dp_device_contracts as runner

HERE = Path(__file__).resolve().parent
TREE = "ca45f86256d486cc41e1a586864bb4315d35124f2e5cbed0a3b4e1b468a04555"
WAIT = "f99a3ec3e1ef2fc96bb12254cedb46bfb8d186b3ef7c2fc468d522c869ec700f"
FAULTS = {
    "drain-bits": ("rdp_run_commands", "let max_cmds = end.wrapping_sub(cur) >> 3;",
                   "let max_cmds = end.wrapping_sub(cur) >> 3;\n    n64.dp_bits = n64.dp_bits ^ 1;"),
    "start-age": ("rdp_write_mmio_n64", "let pending = n64.dp_depth != 0;",
                  "if offset == 0 { n64.dp_age = 1; } let pending = n64.dp_depth != 0;"),
    "empty-age": ("tick_rdp", "let prior = n64.dp_depth;",
                  "let prior = n64.dp_depth;\n    if prior == 0 { n64.dp_age = 1; }"),
}
PUBLIC = ("sync_rdp_mirrors","rdp_read_mmio_n64","rdp_run_commands","tick_rdp","rdp_write_mmio_n64")


@contextmanager
def configured():
    old = runner.TREE,runner.FAULTS
    try:
        runner.TREE,runner.FAULTS = TREE,FAULTS
        yield
    finally:
        runner.TREE,runner.FAULTS = old


def inventory(crates):
    """Check the known source inventory. This is a text audit, not a call-graph theorem."""
    if runner.tree_hash(crates) not in (TREE,WAIT):
        raise ValueError("wrong corrected candidate")
    module = (crates/runner.FILE).read_text()
    if tuple(re.findall(r"^pub fn (\w+)\(",module,re.M))!=PUBLIC:
        raise ValueError("changed API")
    files = {p.relative_to(crates).as_posix() for p in crates.glob("*/src/**/*.rt")
             if re.search(r"\bdp_(?:depth|age|bits)\b",p.read_text())}
    if files!={"n64/src/lib.rt",runner.FILE}:
        raise ValueError("unexpected queue fields")
    sites = {}
    for part in re.split(r"(?m)^(?:pub )?fn ",module)[1:]:
        name = part.split("(")[0]
        assigns = re.findall(r"n64\.(dp_(?:age|depth|bits))\s*(?:>>=|\|=|=(?!=))",part)
        if assigns:
            sites[name] = assigns
    if sites!={"retire_sync":["dp_age","dp_age","dp_bits","dp_depth"],
               "fetch_sync":["dp_bits","dp_depth"]}:
        raise ValueError("unexpected direct writers")
    return sites


if __name__=="__main__":
    with configured():
        runner.main()
