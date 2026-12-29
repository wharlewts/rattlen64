"""Package, replay or audit matched active-video source spans studies offline."""
from argparse import ArgumentParser
import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

from audit_pair import digest, read, require, verify_frame, verify_identity
from run import LIMIT
from viiso import STUDIES, contrast, decode_words, summarize
import check_viiso as check
from physical import HERE, STAGE1, STAGE2, boot
from viwidth_study import trial
from viwidth_transport import cases as geometry_cases, packet


def cases(study):
    rows = geometry_cases(study)
    for row in rows:
        row["replay_cmd"] = f'python3 -B tests/hw_probes/viiso_study.py {study.name} model "$RUNNER" "$BUNDLE" --warm'
    return rows


def validate_rom(study, rom, info):
    require(len(rom) == 0x101000 and digest(rom) == info["rom_sha256"], "image changed")
    require(digest(rom[64:4096]) == STAGE1 and digest(rom[4096:0x1900]) == STAGE2,
            "unexpected boot loader")
    boot.check_payload_envelope(rom, info["payload_size"], info["payload_sha256"])
    kernel = check.kernel(study.name)
    offset = 0x1960 + check.BASE - boot.ENTRY_POINT
    require(info["address"] == check.BASE and info["words"] == len(kernel)//4
            and digest(kernel) == info["kernel_sha256"] and rom[offset:offset+len(kernel)] == kernel,
            "wrong measured instructions")


def package(study, name, build, out, source):
    payload = (build / (name + ".bin")).read_bytes()
    dis = (build / (name + ".dis")).read_text()
    start = check.check_image(study.name, dis, bytes(4096) + payload)
    staged = build / "staged.bin"
    staged.write_bytes(source["stage2_prefix_bytes"] + boot.build_minimal_elf32(payload))
    rom = out / (name + ".z64")
    subprocess.run([sys.executable, boot.MKZ64_PY, "--ipl3", source["rom_path"],
                    "--payload", staged, "--output", rom, "--title", "RN64 " + name], check=True)
    report = boot.verify_built_rom(rom, payload, source)
    kernel = check.kernel(study.name)
    report.update(address=start, words=len(kernel)//4, kernel_sha256=digest(kernel))
    validate_rom(study, rom.read_bytes(), report)
    return report


def build_pair(study, reference, license_file, out):
    source = boot.verify_libdragon_source(reference, license_file)
    require(source["ipl3_stage1_sha256"] == STAGE1 and source["stage2_prefix_sha256"] == STAGE2,
            "unexpected boot version")
    out.mkdir(parents=True, exist_ok=False)
    names = [study.group, study.group + "-silent"]
    with tempfile.TemporaryDirectory() as tmp:
        build = Path(tmp)
        targets = [build / (n + ext) for n in names for ext in (".dis", ".bin")]
        subprocess.run(["make", "OBSERVE=-DN64P_OBSERVE", "-C", HERE, "BUILD_DIR=" + tmp, *targets], check=True)
        profiles = {n: package(study, n, build, out, source) for n in names}
    require(len({p["rom_sha256"] for p in profiles.values()}) == 2, "duplicate observer variants")
    for name in names:
        (out / (name + ".json")).write_text(json.dumps(cases(study), indent=2) + "\n")
    report = dict(schema=1, discovery=True, stage1=STAGE1, stage2=STAGE2, profiles=profiles,
                  license_sha256=source["license_sha256"])
    (out / "bundle_manifest.json").write_text(json.dumps(report, indent=2) + "\n")


def load_image(study, bundle, name, physical):
    rom = (bundle / (name + ".z64")).read_bytes()
    require(len(rom) == 0x101000 and rom[:4] == bytes.fromhex("80371240"), "wrong VI image")
    manifest = bundle / "bundle_manifest.json"
    if manifest.exists():
        info = read(manifest)
        require(info["discovery"] is True, "missing discovery mode")
        validate_rom(study, rom, info["profiles"][name])
        require(read(bundle / (name + ".json")) == cases(study), "wrong case schema")
    else:
        require(not physical, "physical discovery bundle required")
        check.check_image(study.name, (bundle / (name + ".dis")).read_text(), rom)
    return rom


def model(study, args):
    out = Path(tempfile.mkdtemp(prefix=study.group+"-"))
    print(f"Evidence directory {out}", file=sys.stderr, flush=True)
    used, result = set(), {}
    runner = args.runner.resolve()
    runner_sha256 = digest(runner.read_bytes())
    for mode in ("default", "pipeline"):
        result[mode] = {}
        for name in (study.group, study.group+"-silent"):
            rom = load_image(study, args.bundle, name, args.warm)
            meta = dict(profile=name, mode=mode, domain="I_boot", reset="warm" if args.warm else "cold",
                        memory_bytes=8 << 20, controllers="none", discovery=True, max_steps=LIMIT,
                        runner_sha256=runner_sha256, rom_sha256=digest(rom))
            samples = []
            for idx in range(args.repeat):
                nonce = secrets.randbits(64)
                while not nonce or nonce in used:
                    nonce = secrets.randbits(64)
                used.add(nonce)
                samples.append(trial(study, rom, runner, meta, nonce, out/f"{mode}-{name}-{idx}"))
            scores = contrast(study, samples) if mode == "pipeline" else []
            result[mode][name] = dict(**meta, samples=samples, contrasts=scores)
    report = dict(profiles=result, unique_nonces=len(used))
    (out / "summary.json").write_text(json.dumps(report, indent=2)+"\n")
    return report, any(s["failures"] for mode in result.values()
                       for profile in mode.values() for s in profile["samples"])


def capture(study, path, name, image_id, used):
    manifest = read(path / "manifest.json")
    report = read(path / "run_report.json")
    verify_identity(manifest, read(path / "stage.json"), report, name, "warm", used)
    require(manifest["domain"] == "console" and manifest["memory_bytes"] == 8 << 20
            and manifest["controller_inputs"] == "none" and manifest["rom_sha256"] == image_id
            and manifest["cases"] == cases(study), "wrong source or cases")
    cap = report["capture"]
    blobs = []
    for filename in ("window-a.bin", "window-b.bin", "screen.png"):
        blob = (path / filename).read_bytes()
        require(digest(blob) == cap["sha256"][filename], "changed " + filename)
        blobs.append(blob)
    a, b, screen = blobs
    verify_frame(screen, cap["frame_dimensions"])
    require(len(a) == 24576 and a == b, "need identical dual reads")
    words = packet(study, int(manifest["nonce"], 16), 1, a[:int.from_bytes(a[8:12], "big")])
    source = manifest["commit"], manifest["diff_sha256"]
    return decode_words(study, words, "hardware"), cap["frame_dimensions"], source


def hardware(study, args):
    used, identities = set(), set()
    samples, frames, images = [], [], []
    require(len(args.captures) == 6, "supply three normal then three silent captures")
    for variant, name in enumerate((study.group, study.group+"-silent")):
        rom = load_image(study, args.bundle, name, True)
        images.append(digest(rom))
        for path in args.captures[3*variant:3*variant+3]:
            sample, dimensions, source = capture(study, path, name, images[-1], used)
            samples.append(sample)
            frames.append(dimensions)
            identities.add(source)
    require(len(set(images)) == 2 and len(identities) == 1, "duplicate images or mixed sources")
    commit, diff = identities.pop()
    result = dict(group=study.group, domain="I_boot", reset="warm", memory_bytes=8 << 20,
                  controllers="none", rom_sha256=images, frames=frames, capture_commit=commit,
                  capture_diff=diff, **summarize(study, samples))
    return result, bool(result["varying"] or any(s["failures"] for s in samples))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=STUDIES)
    sub = parser.add_subparsers(dest="action", required=True)
    build = sub.add_parser("build")
    build.add_argument("reference", type=Path)
    build.add_argument("license", type=Path)
    build.add_argument("bundle", type=Path)
    replay = sub.add_parser("model")
    replay.add_argument("runner", type=Path)
    replay.add_argument("bundle", type=Path)
    replay.add_argument("--warm", action="store_true")
    replay.add_argument("--repeat", type=int, default=1, choices=range(1, 4))
    audit = sub.add_parser("audit")
    audit.add_argument("bundle", type=Path)
    audit.add_argument("reset", choices=["warm"])
    audit.add_argument("captures", type=Path, nargs=6)
    args = parser.parse_args()
    study = STUDIES[args.study]
    if args.action == "build":
        build_pair(study, args.reference.resolve(), args.license, args.bundle.resolve())
        return
    report, failed = model(study, args) if args.action == "model" else hardware(study, args)
    print(json.dumps(report, indent=2))
    raise SystemExit(int(failed))


if __name__ == "__main__":
    main()
