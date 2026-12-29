"""Independent 128-word geometry schema. No global profile registration."""
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import zlib

from audit_pair import digest, require
import check_viwidth as check
from physical import HERE, STAGE1, STAGE2, boot
from run import LIMIT
from viwidth import decode_words


def cases(study):
    masks = {"mask_" + k: "0xffffffff" for k in ("expected", "observed", "aux", "detail")}
    cmd = f'python3 -B tests/hw_probes/viwidth_study.py {study.name} model "$RUNNER" "$BUNDLE" --warm'
    return [dict(id=cid, index=i, name=f"{study.group}::{cid}.{i}", seed=cid*100+i,
                 inputs={"row": i}, mode="discovery", expected_spec="measurement only",
                 aux_field="observed", detail_field="reserved (zero)", replay_cmd=cmd, **masks)
            for cid, i in study.keys]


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
    import json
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


def packet(study, nonce, reset, blob, checkpoint=False):
    """Decode only discovery packets for the selected 128-word schema."""
    n = 66 if checkpoint else 128
    require(len(blob) == 56+40*n and blob[-8:-4] == b"END!", "wrong packet size or trailer")
    require(zlib.crc32(blob[:-4]) == int.from_bytes(blob[-4:], "big"), "CRC mismatch")
    header = struct.unpack_from(">3IQ7I", blob)
    require(nonce and reset in (0, 1) and header == (
        0x4e363450, 1, len(blob), nonce, reset, 8 << 20, n, 0, n+1, int(checkpoint), 0),
        "wrong boot or discovery header")
    words = []
    for j, key in enumerate(study.keys[:n]):
        row = struct.unpack_from(">8IQ", blob, 48+j*40)
        require(row[:6] == (j+1, *key, 0, 0, 0) and row[7:] == (0, nonce),
                f"wrong discovery schema at {key}")
        words.append(row[6])
    return words


def decode_log(study, log, nonce, warm, silent, mode):
    lines = log.splitlines()
    enabled = [line for line in lines if line.startswith(b"RATTLEN64_PIPELINE")]
    require(enabled == ([b"RATTLEN64_PIPELINE enabled"] if mode == "pipeline" else []), "timing mismatch")
    primers = [line for line in lines if line.startswith(b"RATTLEN64_WARM_PRIMER")]
    require(len(primers) == int(warm), "wrong boot path")
    if warm:
        match = re.fullmatch(rb"RATTLEN64_WARM_PRIMER steps=(\d+)", primers[0])
        require(match and 0 < int(match[1]) <= LIMIT, "invalid warm primer")
    done = [i for i, line in enumerate(lines) if line.startswith(b"NEMU64_DONE")]
    require(len(done) == 1 and b"NEMU64_ERROR" not in log, "missing or repeated exit")
    end = re.match(rb"NEMU64_DONE reason=emux_exit steps=(\d+) ", lines[done[0]])
    require(end and 0 < int(end[1]) <= LIMIT, "invalid exit or over budget")

    def parts(tag):
        indices = [i for i, line in enumerate(lines) if line.startswith(tag)]
        for i in indices:
            require(re.fullmatch(tag + rb" (?:[a-fA-F0-9]{2}){1,32}", lines[i]), "bad packet line")
        return indices, bytes.fromhex(b"".join(lines[i][5:] for i in indices).decode("ascii"))

    idx, block = parts(b"N64P")
    require(idx and idx[-1] < done[0] and idx == list(range(idx[0], idx[-1]+1)), "fragmented packet")
    words = packet(study, nonce, int(warm), block)
    prior, checkpoint = parts(b"N64C")
    require(bool(prior) != silent, "wrong observer")
    if prior:
        require(prior[-1] < idx[0] and packet(study, nonce, int(warm), checkpoint, True) == words[:66],
                "bad checkpoint sequence")
    return dict(steps=int(end[1]), **decode_words(study, words, mode))
