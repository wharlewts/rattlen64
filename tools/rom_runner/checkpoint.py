"""Compare two separately validated runs of the same C1 input."""
from tools.rom_runner import c1

CONTROL = 20_000_000
FULL = 1_000_000_000
require = c1.require


def compare_prefix(short, long, pad_size=0):
    # END at 20M need not be a TICK. Compare common observations and cumulative bounds.
    for data, budget in ((short, CONTROL), (long, FULL)):
        require(0 < data["cycles"] <= budget and 0 <= data["vi"] <= 10_000
                and (data["cycles"] == budget or data["vi"] == 10_000), "invalid horizon")
    limit = short["cycles"]
    require(long["cycles"] >= limit and long["vi"] >= short["vi"], "reversed horizons")
    if short["vi"] == 10_000 or long["cycles"] == limit:
        require(short == long, "early endpoint divergence")
    later = next((w for w in long["windows"] if w["cycles"] >= limit), None)
    require(later is not None, "missing later window")
    require([w for w in long["windows"][:-1] if w["cycles"] <= limit] == short["windows"][:-1]
            and [e for e in long["edges"] if e["cycle"] <= limit] == short["edges"],
            "control trace divergence")
    # The short END is an extra observation between full-run windows.
    # Reuse the same parser rules, including the exclusive VI bound on TICK.
    if later["cycles"] > limit:
        tag = "END" if later is long["windows"][-1] else "TICK"
        line = " ".join([tag, *[str(later[k]) for k in c1.FIELDS]])
        edges = [e for e in long["edges"] if e["cycle"] <= later["cycles"]]
        c1.window(line, tag, short, pad_size, edges)
    for key in c1.FIELDS:
        if later["cycles"] == limit:
            require(short[key] == later[key], "control endpoint divergence")
        elif key not in {"pc", "origin", "crc", "mi"}:
            require(short[key] <= later[key], "control counter divergence")
    for key in c1.PERSISTENT:
        require(short[key] == (long[key] if long[key] <= limit else 0), "control event divergence")
    for before, after in zip(short["mi_counts"], long["mi_counts"], strict=True):
        require(all(before[k] <= after[k] for k in before), "control MI divergence")
    require(all(a <= b for a, b in zip(short["ip_counts"], long["ip_counts"], strict=True)),
            "control IP divergence")
