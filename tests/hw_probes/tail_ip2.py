"""Offline warm SP tail experiment, registered only inside this CLI."""
from audit_pair import require
import check_tail
from resident_ip2 import Panel, cli, summary

PANEL = Panel("tail", 2840, (21, 22), (16,), check_tail)
GROUP = PANEL.group
EXPECTED = PANEL.expected
registered = PANEL.registered
trial = PANEL.trial
prediction = PANEL.prediction
cycle = PANEL.cycle


def score(report):
    """Score one audit or the two opposite-order blocks in a joint inventory."""
    blocks = report["blocks"]
    if len(blocks) == 1:
        result = PANEL.score(report)
        check_order(result)
        return result
    require(len(blocks) == 2 and report["unique_nonces"] == 12, "need two six-reset blocks")
    require((report["domain"], report["reset"], report["memory_bytes"]) == ("I_boot", "warm", 8 << 20),
            "wrong tail scope")
    sources = {(b["capture_commit"], b["capture_diff"], tuple(b["rom_sha256"])) for b in blocks.values()}
    require(len(sources) == 1, "different source or ROMs between blocks")
    results = {label: PANEL.score_block(b, report["outputs"]) for label, b in blocks.items()}
    require({check_order(result) for result in results.values()} == {False, True}, "need opposite orders")
    rows = [row for result in results.values() for row in result["rows"]]
    splits = {}
    for name, keep in (("first", lambda r: r["run"] % 2 == 1), ("second", lambda r: r["run"] % 2 == 0),
                       ("normal", lambda r: not r["silent"]), ("silent", lambda r: r["silent"]),
                       ("total", lambda r: True)):
        splits[name] = summary([c for r in rows if keep(r) for c in r["cycles"]])
    return dict(blocks=results, **splits)


def check_order(result):
    order = [row["silent"] for row in result["rows"]]
    require(order == order[:2] * 3, "inconsistent within-block order")
    return order[0]


if __name__ == "__main__":
    cli(PANEL, __doc__, score)
