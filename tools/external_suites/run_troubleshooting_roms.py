#!/usr/bin/env python3
"""Run bounded boot and framebuffer diagnostics from pinned troubleshooting ROMs."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import urllib.request

MEMTEST_URL = "https://github.com/rasky/n64memtest/releases/download/v0.9/n64memtest.z64"
MEMTEST_SHA256 = "9fcc69d4d0a034ee3c270841fa11da4dcd720b70bf0968178692a05085521bbc"
FRAME_LINE = re.compile(r"^NEMU64_FRAMEBUFFER width=(\d+) height=(\d+) bpp=([24]) origin=0x[0-9A-Fa-f]+$", re.M)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def memtest_image(path):
    if not path.is_file():
        with urllib.request.urlopen(MEMTEST_URL, timeout=45) as response:
            image = response.read(65537)
        if digest(image) != MEMTEST_SHA256:
            raise ValueError("N64Memtest download differs from the pinned release")
        path.write_bytes(image)
    if digest(path.read_bytes()) != MEMTEST_SHA256:
        raise ValueError("N64Memtest ROM differs from the pinned release")
    return path


def convert_frame(source, target, metadata):
    width, height, bpp = map(int, metadata.groups())
    native = source.read_bytes()
    if not width or not height or len(native) != width * height * bpp:
        raise ValueError("wrong native framebuffer size")
    rgb = bytearray(width * height * 3)
    for pixel in range(width * height):
        src = pixel * bpp
        dst = pixel * 3
        if bpp == 4:
            rgb[dst:dst + 3] = native[src:src + 3]
            continue
        word = (native[src] << 8) | native[src + 1]
        for channel, shift in enumerate((11, 6, 1)):
            value = (word >> shift) & 31
            rgb[dst + channel] = (value << 3) | (value >> 2)
    target.write_bytes(f"P6\n{width} {height}\n255\n".encode() + rgb)
    return {"width": width, "height": height, "bytes_per_pixel": bpp,
            "native_sha256": digest(native), "image": target.name}


def run(runner, output, case, rom, steps, mode, timeout):
    base = output / f"{case}-{mode}"
    flags = ["--pipeline"] if mode == "pipeline" else []
    if case == "memtest":
        flags += ["--no-controller", "--framebuffer", str(base.with_suffix(".raw")), "240"]
    result = {"case": case, "mode": mode, "rom_sha256": digest(rom.read_bytes()),
              "step_budget": steps, "status": "ERROR", "log": base.with_suffix(".log").name}
    with base.with_suffix(".log").open("wb") as log:
        try:
            completed = subprocess.run([str(runner), str(rom), str(steps), *flags],
                                       stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {**result, "status": "TIMEOUT"}
    log_bytes = base.with_suffix(".log").read_bytes()
    text = log_bytes.decode(errors="replace")
    completions = re.findall(r"^NEMU64_DONE .*", text, re.M)
    result.update(log_sha256=digest(log_bytes), exit_code=completed.returncode,
                  completion=completions[0] if len(completions) == 1 else None)
    if (completed.returncode or "NEMU64_ERROR" in text or len(completions) != 1
            or text.startswith("RATTLEN64_PIPELINE enabled\n") != (mode == "pipeline")):
        return result
    if case == "systemcrash":
        if ("n64-systemcrash is alive" in text and "Loaded state: curtest=0" in text
                and "Running crasher" not in text):
            result["status"] = "BOOT_OBSERVED"
        return result
    frames = list(FRAME_LINE.finditer(text))
    if len(frames) == 1:
        try:
            result["frame"] = convert_frame(base.with_suffix(".raw"), base.with_suffix(".ppm"), frames[0])
        except (OSError, ValueError) as error:
            return {**result, "frame_error": str(error)}
        result["status"] = "FRAME_OBSERVED"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="fresh output directory")
    parser.add_argument("--systemcrash", type=Path, help="locally built ROM for boot/menu observation")
    parser.add_argument("--memtest-steps", type=int, default=200_000_000)
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    runner, out = args.runner.resolve(), args.out.resolve()
    if args.memtest_steps < 1 or args.timeout < 1:
        parser.error("step budget and timeout must be positive")
    out.mkdir(parents=True, exist_ok=False)
    images = [("memtest", memtest_image(out / "n64memtest-v0.9.z64"), args.memtest_steps)]
    if args.systemcrash:
        images.append(("systemcrash", args.systemcrash.resolve(), 15_000_000))
    results = []
    for case, rom, steps in images:
        for mode in ("default", "pipeline"):
            result = run(runner, out, case, rom, steps, mode, args.timeout)
            results.append(result)
            print(f"{case} {mode} {result['status']}", flush=True)
    (out / "results.json").write_text(json.dumps({
        "runner_sha256": digest(runner.read_bytes()),
        "scope": "Bounded software diagnostics. Observed frames and menus are not conformance passes.",
        "results": results,
    }, indent=2) + "\n")
    return int(any(result["status"] in ("ERROR", "TIMEOUT") for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
