"""Offline-only paired Count replays. Keep challenges, model images and logs private."""
from argparse import ArgumentParser
from pathlib import Path
import re
import subprocess
import tempfile

from audit_pair import digest, require
import drain_ip2 as probe
import drain_qualification_images as images
import drain_qualification_predictions as predictions

PLAN = "ff81756622e0ee7240281df6299f271897f161dfdcd8b70bfd3df8c36d087a0b"
RUNNER = "704d7d741a06e3aab04cbc29239856a0cf1ee4b3a032ed211626a611b2a952d0"
TRACER = "cdd143ffde3c1ead52c3c647412a15054a36445bd61495034eeaae9aa262328f"
WAKE = "9ba68be140fe3094a30892712d278b436074f23846b5547a3e88a1580a333c1d"
FOLLOW = "17549ef1ff9a06b381b957d6281c22203bd7a308f56e7c44eb37df167121006b"
BATCHES = ("first", "second", "held")
ROM = {"stub": probe.ROM_SHA256, "elf": list(images.IMAGES.values())}


def verify_plan():
    require(digest((probe.HERE / "count_drift_plan.md").read_bytes()) == PLAN, "changed plan")
    require(probe.runner_ids()["wait_first"][1] == RUNNER, "wrong phase-3 runner")


def sources(stubs, bundle):
    roms = {"elf": images.load(bundle),
            "stub": [(stubs / (name + ".z64")).read_bytes() for name in images.NAMES]}
    for kind, rows in roms.items():
        for i, name in enumerate(images.NAMES):
            require(digest(rows[i]) == ROM[kind][i], "wrong image")
            offset = 0x1960 if kind == "elf" else 4096
            images.check_payload(name, rows[i][offset:offset+images.PAYLOADS[name][0]])
    return roms


def plans(batches):
    verify_plan()
    predictions.check_freeze(*batches)
    for label, batch in zip(BATCHES, batches, strict=True):
        original = batch / "wait_first-3"
        nonce = probe.read_report(original.with_suffix(".pre.json"))["nonce"]
        for kind in ROM:
            for i, observer in enumerate(predictions.OBSERVERS):
                pre = dict(batch=label, observer=observer, loader=kind, nonce=nonce,
                           rom_sha256=ROM[kind][i], runner_sha256=RUNNER, tracer_sha256=TRACER,
                           plan_sha256=PLAN, domain="I_boot", controllers="none", memory_bytes=8<<20,
                           pipeline=True, phase=3, reset="warm", max_steps=probe.run.LIMIT)
                receipt = None
                if kind == "elf" and i == 1:
                    receipt = probe.read_report(original.with_suffix(".result.json"))
                yield f"{label}-{kind}-{observer}", pre, receipt


def decode(pre, log, receipt):
    nonce = int(pre["nonce"], 16)
    silent = pre["observer"] == "silent"
    with probe.registered():
        steps, rows = probe.decode_candidate(probe.GROUP, nonce, log, silent)
    lines = log.splitlines()
    require(re.fullmatch(rb"RATTLEN64_WARM_PRIMER steps=[1-9][0-9]*", lines[1]),
            "wrong primer order")
    cursor = 2
    for tag, size in ((b"N64C ", 0 if silent else 2056), (b"N64P ", 3976)):
        for offset in range(0, size, 32):
            require(cursor < len(lines) and len(lines[cursor]) == 5 + 2*min(32, size-offset)
                    and re.fullmatch(tag+rb"[0-9a-fA-F]+", lines[cursor]), "wrong record chunks")
            cursor += 1
    require(lines[cursor:-1] in ([], [b""]) and lines[-1].startswith(b"NEMU64_DONE "),
            "wrong exit order")
    primer = int(lines[1].split(b"=")[1])
    aux = [r[6] for r in rows]
    predictions.decode(aux)
    result = dict(steps=steps, primer_steps=primer, aux=aux, log_sha256=digest(log))
    if receipt is not None:
        require(all(receipt[k] == v for k, v in result.items()), "original silent receipt drift")
    return result


def wake(args):
    require(digest((probe.HERE / "count_wake_plan.md").read_bytes()) == FOLLOW, "changed follow-up")
    require(digest(args.runner.read_bytes()) == RUNNER, "wrong original runner")
    image = sources(args.stubs, args.bundle)["elf"][1]
    for name, pre, receipt in plans(args.batches):
        if receipt is None:
            continue
        directory = args.out / name
        require(probe.read_report(directory / "manifest.json") == pre, "wrong follow-up inputs")
        with (directory / "wake.json").open("xb") as fp:
            fp.write(probe.canonical(dict(**pre, follow_sha256=FOLLOW, wake_sha256=WAKE)))
        with tempfile.TemporaryDirectory() as tmp:
            cart = Path(tmp) / "input.z64"
            with cart.open("xb") as f:
                f.write(image)
                f.seek(0x03f00fc0)
                f.write(bytes.fromhex(pre["nonce"]))
            require(digest(args.tracer.read_bytes()) == WAKE, "wrong follow-up runner")
            proc = subprocess.run([args.tracer.resolve(), cart, str(probe.run.LIMIT), "--pipeline"],
                                  capture_output=True, check=True, timeout=120)
            require(proc.stdout == (directory / "0.log").read_bytes(), "follow-up drift")
            decode(pre, proc.stdout, receipt)
            (directory / "wake.txt").write_bytes(proc.stderr)
            (directory / "wake.log").write_bytes(proc.stdout)


def run(args):
    if args.wake:
        return wake(args)
    roms = sources(args.stubs, args.bundle)
    runners = [(args.runner.resolve(), RUNNER), (args.tracer.resolve(), TRACER)]
    out = args.out.resolve()
    require(not out.is_relative_to(probe.HERE.parents[1]), "private outputs only")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, pre, receipt in plans(args.batches):
        directory = out / name
        directory.mkdir()
        (directory / "manifest.json").write_bytes(probe.canonical(pre))
        image = roms[pre["loader"]][predictions.OBSERVERS.index(pre["observer"])]
        with tempfile.TemporaryDirectory() as tmp:
            cart = Path(tmp) / "input.z64"
            with cart.open("xb") as f:
                f.write(image)
                f.seek(0x03f00fc0)
                f.write(bytes.fromhex(pre["nonce"]))
            for i, (runner, sha) in enumerate(runners):
                require(digest(runner.read_bytes()) == sha, "wrong runner")
                proc = subprocess.run([runner, cart, str(probe.run.LIMIT), "--pipeline"],
                                      capture_output=True, check=True, timeout=120)
                (directory / f"{i}.log").write_bytes(proc.stdout)
                if i:
                    (directory / "events.txt").write_bytes(proc.stderr)
                    require(proc.stdout == (directory / "0.log").read_bytes(), "instrumentation drift")
                decode(pre, proc.stdout, receipt)
        print(name, "verified", flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--wake", action="store_true")
    for arg in ("stubs", "bundle", "runner", "tracer", "out"):
        cli.add_argument(arg, type=Path)
    cli.add_argument("batches", type=Path, nargs=3, help="original first, second and held directories")
    run(cli.parse_args())
