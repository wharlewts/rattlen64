"""Package a verified regression pair for a lab operator, without device I/O."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import check_ai
import check_alu64
import check_blind
import check_burst
import check_conflict
import check_cpu
import check_cross
import check_edge
import check_edges
import check_exc
import check_fifo
import check_fill
import check_fine
import check_flush
import check_fp
import check_fpext
import check_gap
import check_ip
import check_irq
import check_join
import check_latch
import check_line
import check_markdma
import check_marker
import check_maskall
import check_multi
import check_nested
import check_offsets
import check_order
import check_paused
import check_phase
import check_pi
import check_post
import check_predict
import check_queue
import check_regs
import check_retained
import check_rg
import check_rspvu
import check_si
import check_sibits
import check_silicon
import check_silicon2
import check_siword
import check_repeat
import check_swap
import check_progress
import check_terminal
import check_earlyack
import check_sled
import check_sp
import check_tlbext
import check_tones
import check_zero
import check_vi
from run import EXPECTED, GROUPS, SI_PROFILES, decode_block

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "console_loader"))
import boot_image as boot
sys.path.pop(0)

CHECKERS = (
    check_ai, check_alu64, check_blind, check_burst, check_conflict, check_cpu, check_cross, check_edge,
    check_edges, check_exc, check_fifo, check_fill, check_fine, check_flush, check_fp, check_fpext,
    check_gap, check_ip, check_irq, check_join, check_latch, check_line, check_markdma,
    check_marker, check_maskall, check_multi, check_nested, check_offsets, check_order,
    check_paused, check_phase, check_pi, check_post, check_predict, check_queue, check_regs,
    check_retained, check_rg, check_rspvu, check_si, check_sibits, check_silicon, check_silicon2, check_siword, check_repeat, check_swap, check_progress, check_terminal, check_earlyack, check_sled, check_sp,
    check_tlbext, check_tones, check_vi, check_zero,
)
CHECKS = {"next_" + c.__name__.removeprefix("check_"): c for c in CHECKERS}
STAGE1 = "29ffcd7b324acc744137796a26014931d746baac48400e2102bb0a4f95fce429"
STAGE2 = "b5802637d2b955a634e15ba1eb77a798f74953553032b245f4bb1c5f640a2d7b"


def cases(group, discovery=False):
    control, first, counts = GROUPS[group]
    ids = [control, *range(first, first + len(counts) - 1)]
    masks = {"mask_" + k: "0xffffffff" for k in ("expected", "observed", "aux", "detail")}
    return [dict(id=cid, index=i, name=f"{group}::{cid}.{i}", seed=cid * 100 + i,
                 inputs={"row": i}, mode="discovery" if discovery else "expected", expected_spec=f"word == {EXPECTED[cid, i]:#010x}",
                 aux_field="observed" if discovery else "reserved (zero)",
                 detail_field="model prediction" if discovery else "reserved (zero)",
                 replay_cmd=f"python3 tests/hw_probes/run.py --group {group} --runner \"$RUNNER\"",
                 **masks) for cid, count in zip(ids, counts) for i in range(count)]


def package(group, name, build, out, source, discovery):
    payload = (build / (name + ".bin")).read_bytes()
    dis = (build / (name + ".dis")).read_text()
    # The word checker expects a 4 KiB header. Never copy the emulator stub.
    start = CHECKS[group].check_image(dis, bytes(4096) + payload)
    staged = build / "staged.bin"
    staged.write_bytes(source["stage2_prefix_bytes"] + boot.build_minimal_elf32(payload))
    rom = out / (name + ".z64")
    subprocess.run([sys.executable, boot.MKZ64_PY, "--ipl3", source["rom_path"],
                    "--payload", staged, "--output", rom, "--title", "RN64 " + name], check=True)
    report = boot.verify_built_rom(rom, payload, source)
    data = rom.read_bytes()
    if sha256(data[64:4096]).hexdigest() != STAGE1 or sha256(data[4096:0x1900]).hexdigest() != STAGE2:
        raise ValueError("unrecognized physical boot stages")
    if group in ("next_pi", "next_burst", "next_irq"):
        check_pi.check_sentinel(data)
    offset = int(report["payload_rom_offset"], 16) + start - boot.ENTRY_POINT
    kernel = CHECKS[group].KERNEL
    if data[offset:offset + len(kernel)] != kernel:
        raise ValueError("physical kernel mismatch")
    report.update(address=start, words=len(kernel)//4, kernel_sha256=sha256(kernel).hexdigest())
    (out / (name + ".json")).write_text(json.dumps(cases(group, discovery), indent=2) + "\n")
    return report


def build_pair(group, reference, license_file, out, discovery=False):
    if group in SI_PROFILES and not discovery:
        raise ValueError("physical controller state requires discovery")
    source = boot.verify_libdragon_source(reference, license_file)
    if source["ipl3_stage1_sha256"] != STAGE1 or source["stage2_prefix_sha256"] != STAGE2:
        raise ValueError("unexpected libdragon version")
    out.mkdir(parents=True, exist_ok=False)
    names = [group, group + "-silent"]
    with tempfile.TemporaryDirectory() as tmp:
        build = Path(tmp)
        targets = [build / (n + ext) for n in names for ext in (".dis", ".bin")]
        observe = "OBSERVE=-DN64P_OBSERVE" if discovery else "OBSERVE="
        subprocess.run(["make", observe, "-C", HERE, "BUILD_DIR=" + tmp, *targets], check=True)
        profiles = {n: package(group, n, build, out, source, discovery) for n in names}
    if len({p["address"] for p in profiles.values()}) != 1:
        raise ValueError("different kernel addresses")
    report = dict(schema=1, discovery=discovery, stage1=STAGE1, stage2=STAGE2, profiles=profiles,
                  license_sha256=source["license_sha256"])
    (out / "bundle_manifest.json").write_text(json.dumps(report, indent=2) + "\n")


def check_capture(group, manifest, rom, a, b, discovery=False):
    if (manifest["domain"] != "console" or manifest["profile"].removesuffix("-silent") != group
            or manifest["memory_bytes"] != 8 << 20 or manifest["controller_inputs"] != "none"
            or manifest["rom_sha256"] != sha256(rom).hexdigest() or manifest["cases"] != cases(group, discovery)):
        raise ValueError("unexpected run identity")
    if len(a) != 24576 or a != b:
        raise ValueError("require two identical 24 KiB reads")
    reset = {"warm": 1, "cold": 0}[manifest["reset"]]
    return decode_block(group, int(manifest["nonce"], 16), a[:int.from_bytes(a[8:12], "big")], reset, discovery)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=CHECKS)
    parser.add_argument("--discovery", action="store_true", help="Record all observed and predicted words without guest assertions")
    parser.add_argument("reference", type=Path)
    parser.add_argument("license", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    build_pair(args.group, args.reference.resolve(), args.license, args.out.resolve(), args.discovery)
