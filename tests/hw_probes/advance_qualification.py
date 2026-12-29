"""Offline qualification of the serialized SI physical observer pair."""
from argparse import ArgumentParser
import json
from pathlib import Path
import re
import secrets
import subprocess
import tempfile

import advance
from advance_qualification_images import IMAGES, PAIR, build, canonical, load, manifest, private, read
from audit_pair import digest, require
from physical import boot

RUNNERS = {
    "overlap": "0c6cf5446ea83139a7c71c04b7873d34874e274f2a83a0743cdc74733e0ad4ea",
    "wait_first": "919db9eef86e7875e3dd0d81aa7e6d1b47ec2fdcb349a9570220b2bae630fb84",
}
SCOPE = dict(domain="I_boot", memory_bytes=8 << 20, controller_inputs="none", reset="warm",
             pipeline=True, phase=0, max_steps=advance.LIMIT, loader="libdragon")
BYTES = 56 + 40*len(advance.KEYS)
# Historical stub model output in docs/validation/advance-model.json.
REFERENCE = "8ae3a28faf715370d3b72004aecedf9d9b496ead4b00ff3585990dbf2eba02f7"


def plan(kind, name, nonce):
    return dict(schema=1, **SCOPE, profile=name, rom_sha256=IMAGES[name],
                kind=kind, runner_sha256=RUNNERS[kind], nonce=nonce,
                bundle_sha256=digest(canonical(manifest())))


def check_log(log):
    """Require a single primer, a single final block and a clean bounded exit."""
    lines = [line for line in log.splitlines() if line]
    chunks = (BYTES+31)//32
    require(len(lines) == chunks+3 and lines[0] == b"RATTLEN64_PIPELINE enabled"
            and re.fullmatch(rb"RATTLEN64_WARM_PRIMER steps=[1-9][0-9]*", lines[1]),
            "unexpected warm session")
    for i, line in enumerate(lines[2:-1]):
        size = 2*min(32, BYTES-32*i)
        require(len(line) == 5+size and re.fullmatch(b"N64P [0-9a-f]+", line),
                "malformed discovery line")
    require(re.fullmatch(rb"NEMU64_DONE reason=emux_exit steps=[1-9][0-9]* final_pc=0x[0-9a-fA-F]{16}"
                         rb" status=0x[0-9a-fA-F]{8} cause=0x[0-9a-fA-F]{8} epc=0x[0-9a-fA-F]{16}",
                         lines[-1]), "bad model exit")
    for line in (lines[1], lines[-1]):
        require(int(line.split(b"steps=")[1].split()[0]) <= advance.LIMIT, "step budget exceeded")


def decode(log, nonce):
    check_log(log)
    require(type(nonce) is int and 0 < nonce < 2**64 and nonce >> 32 and nonce & 0xffffffff,
            "missing challenge half")
    result = advance.decode(log, nonce, warm=True)
    require(result["valid"], "failed SI control, completion, frame, guard or ACK")
    return result


def windows(a, b, nonce):
    """Check archived transport bytes only. This gives no capture provenance."""
    require(type(a) is bytes and type(b) is bytes and len(a) == 3*8192 and a == b,
            "need identical dual 24 KiB windows")
    require(type(nonce) is int, "invalid challenge")
    for start in (8192, 16384):
        require(a[start:start+48] == bytes(48), "unexpected checkpoint header")
    words = advance.packet(a[:BYTES], nonce)
    return dict(words=words, **score(words))


def fresh(seen):
    while True:
        challenge = secrets.token_hex(8)
        if challenge not in seen and int(challenge[:8], 16) and int(challenge[8:], 16):
            return challenge


def check_pre(pre, kind, name, seen):
    require(type(pre) is dict, "invalid model manifest")
    challenge = pre.get("nonce")
    require(type(challenge) is str and re.fullmatch("[0-9a-f]{16}", challenge)
            and int(challenge[:8], 16) and int(challenge[8:], 16) and challenge not in seen,
            "invalid or reused model challenge")
    require(canonical(pre) == canonical(plan(kind, name, challenge)), "wrong experiment identity")
    seen.add(challenge)
    return int(challenge, 16)


def replay(runner, rom, nonce):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "boot.z64"
        with path.open("xb") as f:
            f.write(rom)
            f.seek(boot.HOST_NONCE_OFFSET)
            f.write(nonce.to_bytes(8, "big"))
        return subprocess.run([runner.resolve(), path, str(advance.LIMIT), "--pipeline"],
                              capture_output=True, timeout=120, check=True).stdout


def predict(bundle, out, executables):
    images = load(bundle)
    require([digest(p.read_bytes()) for p in executables] == list(RUNNERS.values()),
            "wrong runner identities or order")
    private(out)
    seen = set()
    for kind, runner in zip(RUNNERS, executables, strict=True):
        for name in PAIR:
            base = out / (kind+"-"+name)
            pre = plan(kind, name, fresh(seen))
            base.with_suffix(".pre.json").write_bytes(canonical(pre))
            nonce = check_pre(read(base.with_suffix(".pre.json")), kind, name, seen)
            require(digest(runner.read_bytes()) == RUNNERS[kind], "changed runner")
            log = replay(runner, images[name], nonce)
            base.with_suffix(".log").write_bytes(log)
            # Stop before issuing another model run on any transport or control fault.
            decode(log, nonce)
    summary = reconstruct(out)
    (out / "summary.json").write_bytes(canonical(summary)+b"\n")
    return verify(out)


def reconstruct(out):
    seen, vectors, runs = set(), {}, {}
    for kind in RUNNERS:
        runs[kind] = {}
        for name in PAIR:
            base = out / (kind+"-"+name)
            nonce = check_pre(read(base.with_suffix(".pre.json")), kind, name, seen)
            result = decode(base.with_suffix(".log").read_bytes(), nonce)
            key = digest(canonical(result["words"]))
            vectors[key] = result["words"]
            runs[kind][name] = dict(steps=result["steps"], primer_steps=result["primer_steps"],
                                    words_sha256=key)
    return summary_for(runs, vectors)


def summary_for(runs, vectors):
    return dict(schema=1, **SCOPE, runner_sha256=RUNNERS, rom_sha256=IMAGES,
                bundle_sha256=digest(canonical(manifest())), runs=runs, observations=vectors,
                scores={k: score(v) for k, v in vectors.items()}, unresolved_per_observer=4,
                historical_words_sha256=REFERENCE, model_drift=set(vectors) != {REFERENCE})


def score(words):
    result = advance.diagnose(words)
    require(result["valid"], "unqualified SI observation")
    return dict(brackets=[t["bracket"] for t in result["trials"]],
                early=[t["early"] for t in result["trials"]],
                differences=result["differences"], matches=result["matches"], failed_controls=0)


def check_summary(summary):
    """Recompute scores and check scope without private challenge values or logs."""
    require(type(summary) is dict and type(summary.get("runs")) is dict
            and type(summary.get("observations")) is dict, "invalid report shape")
    runs, vectors = summary["runs"], summary["observations"]
    require(set(runs) == set(RUNNERS), "wrong candidate inventory")
    used = set()
    for pair in runs.values():
        require(type(pair) is dict and set(pair) == set(PAIR), "wrong observer inventory")
        for leg in pair.values():
            require(type(leg) is dict and set(leg) == {"steps", "primer_steps", "words_sha256"}
                    and all(type(leg[k]) is int and 0 < leg[k] <= advance.LIMIT
                            for k in ("steps", "primer_steps")), "invalid model horizon")
            require(type(leg["words_sha256"]) is str, "invalid observation reference")
            used.add(leg["words_sha256"])
    require(set(vectors) == used, "missing or unused observations")
    require(all(type(words) is list and digest(canonical(words)) == k
                for k, words in vectors.items()), "changed observations")
    expected = summary_for(runs, vectors)
    require(canonical(expected) == canonical(summary), "changed summary or scope")
    return expected


def verify(out):
    summary = reconstruct(out)
    require(canonical(read(out / "summary.json")) == canonical(summary), "changed qualification result")
    return check_summary(summary)


def main():
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    command = sub.add_parser("build")
    command.add_argument("reference", type=Path)
    command.add_argument("license", type=Path)
    command.add_argument("bundle", type=Path)
    sub.add_parser("verify-bundle").add_argument("bundle", type=Path)
    command = sub.add_parser("predict")
    command.add_argument("bundle", type=Path)
    command.add_argument("out", type=Path)
    command.add_argument("runners", type=Path, nargs=2)
    sub.add_parser("verify").add_argument("out", type=Path)
    sub.add_parser("check-summary").add_argument("report", type=Path)
    args = parser.parse_args()
    if args.action == "build":
        result = build(args.reference, args.license, args.bundle)
    elif args.action == "verify-bundle":
        load(args.bundle)
        result = manifest()
    elif args.action == "check-summary":
        result = check_summary(read(args.report))
    elif args.action == "predict":
        result = predict(args.bundle, args.out, args.runners)
    else:
        result = verify(args.out)
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result.get("model_drift", False)))


if __name__ == "__main__":
    main()
