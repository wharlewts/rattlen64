"""Compare eight warm DP model jobs with every exact-image archived observation."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

import log_review as log
from log_review import require
import triage
from campaign import restore
import earlyack
import flush
import progress
import terminal

# Sorted by ledger key, eight original nonces as big-endian 64-bit words.
CHALLENGES = "1042b36810dcf77e2a9b2ba7095981a97e22257d054554041eb0890f64914aca"
MODULES = {f"next_{p.__name__}": p for p in (terminal, earlyack, progress, flush)}
SCOPE = dict(ledger=log.HASH, history=triage.PIN, challenges=CHALLENGES,
             domain="I_boot", reset="warm", memory_bytes=8 << 20, controllers="none",
             pipeline=True, max_steps=50_000_000, discovery=True)
ROOT = log.HERE / "dp-retirement"
BASELINES = {
    "overlap": ("framed", "5076299b878c390fac2470fa4615f9548cb0d7f98ba9d2e20074d9083eec8582"),
    "wait": ("drain", "1cda21622ccf848a01e784bbee13fe4cce8d724c27acde9deb3c3dc1ee741d87"),
}


def jobs():
    book = log.ledger()
    names = [f"obs-{group[5:]}-{group}{suffix}-pipeline" for group in MODULES for suffix in ("", "-silent")]
    return {k: book[k]["image"] for k in sorted(names)}


def valid_hash(h):
    return type(h) is str and re.fullmatch("[0-9a-f]{64}", h) is not None


def inputs(folder):
    tokens = json.loads((folder / "inputs").read_bytes())
    keys = jobs()
    require(all(k in tokens and type(tokens[k]) is int and 0 < tokens[k] < 2**64 for k in keys),
            "missing DP input")
    packed = b"".join(tokens[k].to_bytes(8, "big") for k in keys)
    require(sha256(packed).hexdigest() == CHALLENGES, "unmatched DP challenges")
    return tokens


def decode(folder, key, image, runner, token):
    group = log.profile(key)
    silent = key.endswith("-silent-pipeline")
    name = group + ("-silent" if silent else "")
    path = folder / "replayed" / key
    meta = json.loads((path / (name+".json")).read_bytes())
    raw = (path / (name+".log")).read_bytes()
    require(raw.startswith(b"RATTLEN64_PIPELINE enabled\nRATTLEN64_WARM_PRIMER steps=")
            and raw.count(b"RATTLEN64_PIPELINE") == 1, "wrong mode or primer order")
    steps, rows = log.run._decode_session(group, token, raw, True, silent, True)
    primer = int(re.search(rb"RATTLEN64_WARM_PRIMER steps=(\d+)", raw)[1])
    expected = dict(profile=name, pipeline=True, nonce=f"{token:016x}", domain="I_boot",
                    reset="warm", memory_bytes=8 << 20, controllers="none", discovery=True,
                    max_steps=50_000_000, runner_sha256=runner, rom_sha256=image)
    delta = [[r[1], r[2], r[7], r[6]] for r in rows if r[6] != r[7]]
    if not delta:
        expected.update(steps=steps, records=list(map(list, rows)))
    require(json.dumps(meta, sort_keys=True) == json.dumps(expected, sort_keys=True), "wrong manifest")
    packed = b"".join(r[6].to_bytes(4, "big") for r in rows)
    return dict(image=image, output=sha256(packed).hexdigest(), stdout=sha256(raw).hexdigest(),
                primer=primer, steps=steps, delta=delta)


def build(folder):
    cold, warm = [x.split()[0] for x in (folder / "hashes").read_text().splitlines()]
    require(valid_hash(cold) and valid_hash(warm) and cold != warm, "invalid matrix runners")
    tokens = inputs(folder)
    records = {k: decode(folder, k, image, warm, tokens[k]) for k, image in jobs().items()}
    return dict(scope=SCOPE, runner=warm, records=records)


def vectors(doc):
    entries = jobs()
    require(doc.keys() == {"scope", "runner", "records"}
            and json.dumps(doc["scope"], sort_keys=True) == json.dumps(SCOPE, sort_keys=True)
            and valid_hash(doc["runner"]) and doc["records"].keys() == entries.keys(),
            "wrong report scope")
    rows = {}
    for k, image in entries.items():
        r = doc["records"][k]
        require(r.keys() == {"image", "output", "stdout", "primer", "steps", "delta"}
                and r["image"] == image and valid_hash(r["stdout"]) and valid_hash(r["output"])
                and all(type(r[f]) is int and 0 < r[f] <= SCOPE["max_steps"] for f in ("primer", "steps")),
                "invalid DP job")
        rows[k] = restore(log.profile(k), r["output"], r["delta"])
    require(len({r["stdout"] for r in doc["records"].values()}) == len(entries),
            "duplicate log")
    return rows


def baseline(variant):
    version, expected = BASELINES[variant]
    raw = (ROOT / (variant + ".json")).read_bytes()
    require(sha256(raw).hexdigest() == expected, "changed reference")
    doc = json.loads(raw)
    book = log.ledger()
    require(all(row["stdout"] == book[key][version+"_sha256"]
                for key, row in doc["records"].items()), "reference not in ledger")
    return doc


def eligible(module, words):
    result = module.diagnose(words)
    require(result["recovered"], f"{module.__name__} recovery failed")
    if module in (progress, flush):
        return result["bracketed"] and result["controls"]
    return all(result[k]["eligible"] for k in ("short", "reserved"))


def panels(module):
    if module in (terminal, earlyack):
        for length in (70, 78):
            yield f"{module.__name__}-{length}", [k for k in module.CASES if module.LENGTHS[k] == length]
    else:
        yield f"{module.__name__}-2048", list(range(1751, 1754)) if module is flush else progress.CASES


def windows(module, words, cid):
    """Map each guest triple to masked STATUS, raw CURRENT, masked MI.DP.

    Flush's immediate CURRENT is equality-only. Preserve it as a Boolean
    and keep the later CURRENT offsets intact.
    """
    if module is flush:
        row = [words[cid, i] for i in range(24)]
        require(row[3] in (0, 1), "flush equality")
        return {"immediate": (row[2], bool(row[3]), row[4]),
                **{label: tuple(row[i:i+3]) for label, i in (("held", 5), ("released", 8), ("idle", 11))}}
    window = module.diagnose(words)["windows"][cid]
    require(window["valid"], "invalid flags or nonmonotonic state")
    return window["samples"]


def joint(module, words, cid):
    length = module.LENGTHS[cid] if module in (terminal, earlyack) else 2048
    end = 0x2e0000 + 8*length
    samples = {}
    for name, (status, current, irq) in windows(module, words, cid).items():
        if type(current) is not bool:
            require(0x2e0000 <= current <= end and not current & 7, "invalid CURRENT")
        at_end = current if type(current) is bool else current == end
        require(not status & ~0x777 and irq in (0, 32), "bad STATUS/IRQ")
        samples[name] = (status, current, irq, at_end, status & 0x160)
    return samples


def compare(module, hardware, observed, cases):
    errors = Counter()
    for key in hardware:
        if key[0] in cases:
            errors.update(words=1, misses=int(hardware[key] != observed[key]))
    for cid in cases:
        actual = joint(module, observed, cid)
        for label, target in joint(module, hardware, cid).items():
            got = actual[label]
            # Current and the IRQ are read sequentially after STATUS.
            errors.update(windows=1, joint_misses=int(got != target),
                          status=int(got[0] != target[0]), current=int(got[1] != target[1]),
                          interrupt=int(got[2] != target[2]), at_end=int(got[3] != target[3]),
                          busy_bits=int(got[4] != target[4]))
            if target[3] and target[4] == 0x60 and target[2] == 0:
                errors.update(delayed=1, delayed_misses=int(got != target))
        if module is earlyack:
            # The postwrite word packs STATUS and IRQ, with no second CURRENT.
            errors.update(post_write=1, post_write_misses=int(observed[cid, 11] >> 19 != hardware[cid, 11] >> 19))
    return errors


def floor(module, runs):
    """Minimum mismatches for separate per-image constants at each word and joint window."""
    variants = [data for _, data in runs]
    def losses(seq):
        return len(variants) - max(Counter(seq).values())
    windows = 0
    for _, cases in panels(module):
        for cid in cases:
            samples = [joint(module, v, cid) for v in variants]
            windows += sum(losses(s[name] for s in samples) for name in samples[0])
    return Counter(words=sum(losses(v[pos] for v in variants) for pos in variants[0]), windows=windows)


def score(doc):
    archives = triage.history()
    results = Counter()
    arms, minimum = {}, Counter()
    groups, differences, failed = {}, [], []
    for key, observed in vectors(doc).items():
        name = log.profile(key)
        module = MODULES[name]
        runs = triage.samples(name, doc["records"][key]["image"], "-silent-" in key, archives)
        require(len(runs) == 3, "unexpected number of historical repeats")
        minimum.update(floor(module, runs))
        if not eligible(module, observed):
            failed.append(key)
        for identity, hardware in runs:
            require(eligible(module, hardware), "invalid historical controls")
            control = (module.GROUP[0], 0)
            require(hardware[control] == observed[control] == module.COMPLETE, "stage")
            results.update(words=1, runs=1)
            for panel, cases in panels(module):
                for cid in cases:
                    counts = compare(module, hardware, observed, (cid,))
                    groups.setdefault(panel, Counter()).update(counts)
                    arms.setdefault(cid, Counter()).update(counts)
                    results.update(counts)
            for pos, expected in hardware.items():
                if observed[pos] != expected:
                    differences.append([key, identity, *pos, expected, observed[pos]])
    require(results["words"] == 2664 and results["runs"] == 24 and results["windows"] == 600
            and len(differences) == results["misses"], "incomplete comparison")
    results["embedded_misses"] = sum(len(row["delta"]) for row in doc["records"].values())
    return dict(total=results, panels=groups, cases=arms, failed_controls=failed,
                differences=differences, minimum=minimum)


def timeline(doc):
    out = {}
    for key, words in vectors(doc).items():
        module = MODULES[log.profile(key)]
        trials = {}
        for _, cases in panels(module):
            for cid in cases:
                samples = {}
                for label, (status, current, irq, *_) in joint(module, words, cid).items():
                    value = current if type(current) is bool else current - 0x2e0000
                    samples[label] = [status, value, irq]
                trials[cid] = dict(before=words[cid, 1], samples=samples)
                if module is earlyack:
                    w = module.diagnose(words)["windows"][cid]
                    trials[cid]["post_write"] = [w["post_status"], w["post_irq"]]
        out[key] = trials
    return out


def transitions(first, second):
    """Score gains and losses at identical job, visit, case and index."""
    def rows(result):
        return {tuple(r[:4]): r[5] for r in result["differences"]}
    a, b = rows(first), rows(second)
    common = a.keys() & b.keys()
    return dict(fixed=len(a.keys()-b.keys()), introduced=len(b.keys()-a.keys()),
                changed_wrong=sum(a[k] != b[k] for k in common), still_wrong=len(common))


def regression_checks(before, after):
    """Extra diagnostics. Do not replace the parent experiment's development criteria."""
    totals = after["total"]
    return dict(eligible=not after["failed_controls"],
                delayed_exact=totals["delayed"] == 72 and not totals["delayed_misses"],
                post_write_exact=totals["post_write"] == 24 and not totals["post_write_misses"],
                no_new_miss=transitions(before, after)["introduced"] == 0,
                no_case_regression=all(row[field] <= before["cases"][cid][field]
                    for cid, row in after["cases"].items() for field in ("misses", "joint_misses")))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("report", type=Path, nargs="?")
    source.add_argument("--build", type=Path)
    parser.add_argument("--rows", action="store_true", help="include each residual and per-case score")
    parser.add_argument("--timeline", action="store_true", help="include STATUS, CURRENT offset and IRQ")
    parser.add_argument("--baseline", choices=BASELINES, help="compare individual word errors")
    args = parser.parse_args()
    doc = build(args.build) if args.build else json.loads(args.report.read_bytes())
    result = score(doc)
    if args.baseline:
        prior = score(baseline(args.baseline))
        result["transitions"] = transitions(prior, result)
        result["regression_checks"] = regression_checks(prior, result)
    if not args.rows:
        result.pop("differences")
        result.pop("cases")
    if args.timeline:
        result["timeline"] = timeline(doc)
    print(json.dumps(doc if args.build else result, sort_keys=True, separators=(",", ":")))
