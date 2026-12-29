"""Rebuild two equal-span warm model comparisons from reduced discovery output."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from viiso import BAND, STUDIES, contrast, decode_words, summarize

ROOT = Path(__file__).resolve().parents[2] / "docs/validation"
VISITS = {
    "hourly-iso": "37338995333af6403786f143cb1c7641c3a4970ba6bcf726998b01d31aa70fde",
    "hourly-geometry": "c5b934c4d6b4ce1171c271f44c8419fd8e05a01cf9aa62a79322eceb26e6d2f0",
}
RUNNERS = {
    "bin-warm": "0c6cf5446ea83139a7c71c04b7873d34874e274f2a83a0743cdc74733e0ad4ea",
    "drain-0": "919db9eef86e7875e3dd0d81aa7e6d1b47ec2fdcb349a9570220b2bae630fb84",
}
WINDOWS = {
    "width": "0a97083dbd66fd4719600e40c6279fa7484c20b5403eeaa786b3c237778122ea",
    "span": "3c9bf23d29a91ea6fc3923d535d6bb726370256340158fb51e76cf2ce78e21a6",
}
SCOPE = dict(domain="I_boot", reset="warm", memory_bytes=8 << 20, controllers="none")
MODES = ("default", "pipeline")
OBSERVERS = ("normal", "silent")
METRICS = ("wide", "narrow", "interaction")
LIMIT = 50_000_000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identical(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def references():
    images, hardware = {}, {}
    for visit, digest in VISITS.items():
        raw = (ROOT / (visit+".json")).read_bytes()
        require(sha256(raw).hexdigest() == digest, "changed hardware archive")
        data = json.loads(raw)
        hardware[visit] = {}
        for span, study in STUDIES.items():
            lab = data[span].get("hardware", data[span])
            require(all(lab[k] == v for k, v in SCOPE.items()) and lab["group"] == study.group
                    and lab["frames"] == ["720x480"]*6, "wrong hardware scope")
            pair = lab["rom_sha256"]
            require(len(set(pair)) == 2 and images.setdefault(span, pair) == pair, "wrong ROMs")
            scores = summarize(study, lab["samples"])
            require(all(identical(lab[k], v) for k, v in scores.items()), "stale visit scores")
            hardware[visit][span] = lab
    return images, hardware


def reduce_inputs(inputs, images, runners=RUNNERS, studies=STUDIES, contrasts=contrast):
    """Losslessly intern ordered model samples. Keep no external strings."""
    vectors, series = {}, {}
    require(len(inputs) == len(studies) * len(runners), "expected two spans per runner")
    it = iter(inputs)
    for variant, digest in runners.items():
        series[variant] = {}
        for span, study in studies.items():
            data = next(it)
            profiles = data["profiles"]
            require(data["unique_nonces"] == 12 and set(profiles) == set(MODES), "bad repeat set")
            series[variant][span] = {}
            for mode in MODES:
                out = series[variant][span][mode] = {}
                require(set(profiles[mode]) == {study.group, study.group+"-silent"}, "wrong profiles")
                for i, observer in enumerate(OBSERVERS):
                    name = study.group + ("-silent" if i else "")
                    profile = profiles[mode][name]
                    meta = dict(**SCOPE, mode=mode, profile=name, discovery=True, max_steps=LIMIT,
                                runner_sha256=digest, rom_sha256=images[span][i])
                    require(all(identical(profile[k], v) for k, v in meta.items()), "wrong replay scope")
                    rows = profile["samples"]
                    require(len(rows) == 3, "need three warm samples")
                    out[observer] = [store(study, mode, row, vectors) for row in rows]
                    expected = [] if mode == "default" else contrasts(study, rows)
                    require(identical(profile["contrasts"], expected), "changed replay contrasts")
    return dict(vectors=vectors, series=series)


def store(study, mode, row, vectors):
    words = row["header"] + sum(row["visits"], []) + row["restore"]
    sample = decode_words(study, words, mode)
    require(identical(dict(**sample, steps=row["steps"]), row), "changed sample")
    vectors[sample["digest"]] = words
    return [sample["digest"], row["steps"]]


def recover(study, mode, refs, vectors, used):
    require(len(refs) == 3, "wrong repeat count")
    rows = []
    for key, steps in refs:
        require(type(steps) is int and 0 < steps <= LIMIT, "wrong model step count")
        row = decode_words(study, vectors[key], mode)
        require(row["digest"] == key, "changed raw words")
        used.add(key)
        rows.append(row)
    return rows


def difference(model, hardware):
    """Signed gap between intervals. A zero gap includes touching intervals."""
    if "invalid controls" in (model["verdict"], hardware["verdict"]):
        return None
    a, b = model["bounds"]
    c, d = hardware["bounds"]
    return a-d if a > d else b-c if b < c else 0


def compare(model, hardware):
    gaps = [difference(model[k], hardware[k]) for k in METRICS]
    mv, hv = (side["interaction"]["verdict"] for side in (model, hardware))
    mismatch = None if None in gaps or "unresolved" in (mv, hv) else mv != hv
    return dict(interaction_bounds=hardware["interaction"]["bounds"], verdict=hv,
                gaps=gaps, interaction_mismatch=mismatch)


def totals(rows, visit):
    pairs = [r["visits"][visit] for r in rows]
    mismatches = [pair["interaction_mismatch"] for pair in pairs]
    return dict(cells=len(rows), verdict_mismatches=mismatches.count(True),
                undecided=mismatches.count(None), invalid=sum(None in p["gaps"] for p in pairs),
                disjoint={k: sum(bool(p["gaps"][i]) for p in pairs) for i, k in enumerate(METRICS)})


def score(variant, vectors, used, hardware):
    controls, cells = {}, []
    require(set(variant) == set(STUDIES), "wrong spans")
    for span, study in STUDIES.items():
        controls[span] = {}
        require(set(variant[span]) == set(MODES), "wrong modes")
        for mode in MODES:
            panel = variant[span][mode]
            require(set(panel) == set(OBSERVERS), "wrong observers")
            controls[span][mode] = {}
            for obs in OBSERVERS:
                rows = recover(study, mode, panel[obs], vectors, used)
                controls[span][mode][obs] = [row["unresolved_controls"] for row in rows]
                if mode == "default":
                    continue
                for idx, item in enumerate(contrast(study, rows)):
                    visits = {}
                    for name, labs in hardware.items():
                        lab = labs[span][obs][idx]
                        require(lab["cases"] == item["cases"] and lab["cpu_bank"] == item["cpu_bank"],
                                "mismatched hardware/runner cells")
                        visits[name] = compare(item, lab)
                    cells.append(dict(span=int(span), observer=obs, cpu_bank=item["cpu_bank"],
                                      bounds=[item[k]["bounds"] for k in METRICS],
                                      paired=item["interaction"]["paired"],
                                      verdict=item["interaction"]["verdict"], visits=visits))
    return dict(controls=controls, cells=cells, totals={v: totals(cells, v) for v in VISITS})


def rebuild(evidence, images, hardware, runners=RUNNERS):
    used = set()
    records = evidence["series"]
    require(set(records) == set(runners) and set(evidence) == {"series", "vectors"}, "wrong runners")
    scores = {v: score(records[v], evidence["vectors"], used, hardware) for v in runners}
    require(used == set(evidence["vectors"]), "unused model outputs")
    controls = {name: {span: [s["unresolved_controls"] for s in lab["samples"]]
                       for span, lab in data.items()} for name, data in hardware.items()}
    return dict(schema=1, **SCOPE, max_steps=LIMIT, band=BAND, metrics=list(METRICS),
                runner_sha256=runners, visit_sha256=VISITS, rom_sha256=images,
                hardware_controls=controls, scores=scores, evidence=evidence)


def verify(report, runners=RUNNERS):
    require(identical(report, rebuild(report["evidence"], *references(), runners)), "changed geometry report")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, nargs="*", help="bin-warm 160,240 then drain-0 160,240")
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--windows", action="store_true", help="use width 160,240 then span 160,240")
    args = parser.parse_args()
    selected = WINDOWS if args.windows else RUNNERS
    if args.verify and not args.inputs:
        verify(json.loads(args.verify.read_text()), selected)
        print("Geometry comparison reconstructed")
    elif not args.verify and len(args.inputs) == 4:
        roms, visits = references()
        raw = [json.loads(p.read_text()) for p in args.inputs]
        print(json.dumps(rebuild(reduce_inputs(raw, roms, selected), roms, visits, selected), separators=(",", ":")))
    else:
        parser.error("provide four model paths or --verify REPORT")
