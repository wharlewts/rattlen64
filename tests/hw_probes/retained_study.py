"""Compare next_retained against four SI initial states after a warm primer.

Use the isolated warm runner with si-fixture.patch. Optionally supply six
private warm captures in normal then silent order. A fixture match is
conditional and leaves the origin of the retained state open.
"""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import secrets
import tempfile

from audit_pair import audit, read, validate_rom
from retained import ACCESSORY, EXPECTED, STATUS, predicted
from run import run


GROUP = "next_retained"
FIXTURES = (None, "pak", "sticky", "both")


def digest(words):
    return sha256(b"".join(words[k].to_bytes(4, "big") for k in EXPECTED)).hexdigest()


def prediction(fixture):
    return {k: predicted(*k, word, fixture) for k, word in EXPECTED.items()}


def compare(sample, models):
    """Reconstruct observations from an audited discovery summary."""
    words = EXPECTED.copy()
    for d in sample["differences"]:
        key = d["id"], d["index"]
        if words[key] != d["model"] or d["model"] == d["hardware"]:
            raise ValueError("invalid SI difference")
        words[key] = d["hardware"]
    if sample["records"] != len(words) or digest(words) != sample["digest"]:
        raise ValueError("invalid SI observation digest")

    def label(key):
        return "%d.%d" % key

    # An idle timeout returns before the next status sample and leaves
    # the rest poisoned. A pad response alone cannot indicate timeout.
    first = next((k for k in sorted(STATUS) if words[k] == 0xdeadbeef), None)
    if first and any(words[k] != 0xdeadbeef for k in words if k >= first):
        raise ValueError("partial SI timeout suffix")
    valid = [k for k in words if not first or k < first]
    states = [k for k in valid if k in STATUS]
    changes = [label(k) for prev, k in zip(states, states[1:]) if (words[prev] ^ words[k]) & 8]
    residual = {name: [label(k) for k in valid if words[k] != table[k]]
                for name, table in models.items()}
    return dict(digest=sample["digest"], entry_status=words[1500, 1], transitions=changes,
                info=[words[k] for k in valid if k in ACCESSORY], differences=residual,
                timeout_at=label(first) if first else None, missing=len(words) - len(valid))


def matrix(runner, images, out, used):
    def trial(config):
        fixture, pipeline, suffix, nonce = config
        path = out / f"{fixture or 'default'}-{int(pipeline)}{suffix}"
        path.mkdir()
        rows = run(runner, GROUP, suffix, path, nonce, pipeline, images, True, True, fixture)
        actual = {(row[1], row[2]): row[6] for row in rows}
        if actual != prediction(fixture):
            raise ValueError(f"unexpected SI state for {path.name}")
        return digest(actual)

    jobs = []
    for fixture in FIXTURES:
        for pipeline in (False, True):
            for suffix in ("", "-silent"):
                nonce = secrets.randbits(64)
                while not nonce or f"{nonce:016x}" in used:
                    nonce = secrets.randbits(64)
                used.add(f"{nonce:016x}")
                jobs.append((fixture, pipeline, suffix, nonce))
    with ThreadPoolExecutor(max_workers=4) as pool:
        hashes = list(pool.map(trial, jobs))
    if len(set(hashes)) != len(FIXTURES):
        raise ValueError("SI fixtures did not separate")
    return {f or "default": prediction(f) for f in FIXTURES}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("images", type=Path)
    parser.add_argument("--captures", type=Path, nargs=6, metavar="PATH")
    args = parser.parse_args()
    bundle = read(args.images / "bundle_manifest.json")
    if bundle.get("discovery") is not True:
        raise ValueError("expected physical discovery images")
    profiles = bundle["profiles"]
    hashes = {}
    for name in (GROUP, GROUP + "-silent"):
        validate_rom((args.images / (name + ".z64")).read_bytes(), profiles[name], GROUP)
        hashes[name] = profiles[name]["rom_sha256"]
    out = Path(tempfile.mkdtemp(prefix="retained-study-"))
    print(out, flush=True)
    used = set()
    models = matrix(args.runner.resolve(), args.images, out, used)
    result = dict(images=hashes, model={name: digest(words) for name, words in models.items()})
    if args.captures:
        data = audit(args.images, GROUP, "warm", args.captures, used, diagnose=True)
        samples = data["runs"] if data.get("drift") else [data]
        result.update(drift=data.get("drift", False), captures=data["captures"],
                      comparisons=[compare(s, models) for s in samples])
    summary = json.dumps(result, indent=2) + "\n"
    (out / "summary.json").write_text(summary)
    print(summary, end="")
    if args.captures and (result["drift"] or any(
            s["missing"] or all(s["differences"].values()) for s in result["comparisons"])):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
