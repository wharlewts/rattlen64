"""Freeze a model-only intervention at the first setup load of case 2925."""
from argparse import ArgumentParser
from hashlib import sha256
import json

from audit_pair import require
import vi_service as service


FORECAST = service.loads.TOOL/"vi-phase-plan.json"
# Indices in Service's seed tuple, perturbations in 562.5 MHz ticks.
SHIFTS = ((4,0), (4,-9), (4,9), (8,-9), (8,9))


def change(initial, mode):
    require(type(mode) is int and 0 <= mode < len(SHIFTS), "unknown intervention")
    modified = list(initial)
    field, delta = SHIFTS[mode]
    modified[field] += delta
    return modified


def difference(a, b):
    changed = [i+1 for i,(x,y) in enumerate(zip(a,b,strict=True)) if sum(x) != sum(y)]
    return [len(changed), changed[0] if changed else None]


def predict(doc):
    targets = {}
    for order, key, i, name in service.inventory():
        if i != 2:
            continue
        seed, expected, total = doc["entries"][name]
        original, setup, measured = service.replay(seed)
        require(original == expected and service.guest(measured) == total, "wrong control")
        targets[name] = []
        for mode in range(len(SHIFTS)):
            snapshots, a, b = service.replay(change(seed,mode))
            targets[name].append(dict(trace=snapshots, guest=service.guest(b),
                    components=service.totals(b), setup=difference(setup,a),
                    measured=difference(measured,b)))
    return dict(parent=sha256(service.ARCHIVE.read_bytes()).hexdigest(),
                patch=sha256((service.loads.TOOL/"vi-phase.patch").read_bytes()).hexdigest(),
                targets=targets)


def summarize(plan):
    columns = []
    for mode in range(len(SHIFTS)):
        rows = list(plan["targets"].values())
        total = [r[mode]["guest"]-r[0]["guest"] for r in rows]
        columns.append([mode,sum(t != 0 for t in total),min(total),max(total),
                        sum(r[mode]["setup"][0] for r in rows),
                        sum(r[mode]["measured"][0] for r in rows)])
    return columns


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--predict", action="store_true")
    args = cli.parse_args()
    forecasts = predict(service.loads.read(service.ARCHIVE))
    if args.predict:
        print(json.dumps(forecasts,separators=(",", ":")))
    else:
        require(forecasts == service.loads.read(FORECAST), "changed frozen predictions")
        print(json.dumps(summarize(forecasts)))
