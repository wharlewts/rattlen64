"""Decode N64P transport and compare complete normalized model records."""
from collections import Counter
import re
import struct
import zlib

from .freeze import LIMIT, digest, encode, require


def decode(blob, nonce):
    require(56 < len(blob) <= 5176 and (len(blob) - 56) % 40 == 0, "size")
    require(blob[-8:-4] == b"END!" and zlib.crc32(blob[:-4]) == int.from_bytes(blob[-4:], "big"),
            "trailer-or-crc")
    count = (len(blob) - 56) // 40
    expected = (0x4E363450, 1, len(blob), nonce, 0, 8388608, count, 0, count + 1, 0, 0)
    require(nonce and struct.unpack_from(">3IQ7I", blob) == expected, "header")
    rows = []
    for i, row in enumerate(struct.iter_unpack(">8IQ", blob[48:-8]), 1):
        require(row[0] == i and row[-1] == nonce, "sequence-or-echo")
        rows.append(row[:-1])
    return rows


def transport(log, nonce):
    require(b"NEMU64_ERROR" not in log and b"RATTLEN64_PIPELINE" not in log, "runner")
    require(log.endswith(b"\n") and b"\r" not in log, "line-endings")
    lines = log[:-1].split(b"\n")
    require(lines and log.count(b"NEMU64_DONE") == 1, "session")
    done = re.fullmatch(rb"NEMU64_DONE reason=(budget|emux_exit) steps=([1-9][0-9]*) "
                        rb"final_pc=0x[0-9A-F]{16} status=0x[0-9A-F]{8} cause=0x[0-9A-F]{8} "
                        rb"epc=0x[0-9A-F]{16} vi_intr=[0-9]+ sp_task=[0-9]+ cic_seed=0x[0-9A-F]{2}",
                        lines[-1])
    require(done and len(done[2]) <= 8 and int(done[2]) <= LIMIT, "done")
    steps = int(done[2])
    if done[1] == b"budget":
        require(steps == LIMIT, "budget")
        return steps, None
    parts = lines[:-2]
    require(parts and lines[-2] == b"", "fragments")
    require(all(re.fullmatch(rb"N64P (?:[a-fA-F0-9]{2})+", line) for line in parts), "hex")
    blob = bytes.fromhex(b"".join(line[5:] for line in parts).decode())
    return steps, decode(blob, nonce)


def records_hash(rows):
    return digest(b"".join(struct.pack(">8I", *r) for r in rows))


def localize(archive, current):
    """Only attribute changes if we recover the archived *whole* normalized digest."""
    model = archive["engines"]["rattlen64"]
    if model["records"] != len(current):
        return None
    # Equal observe fields are elided. Keep either observed or predicted
    # as the repeated value, but accept neither without the original hash.
    for field in (6, 7):
        prior = reconstruct(archive, current, field)
        if records_hash(prior) == model["records_sha256"]:
            peers = peer_blocks(archive, prior)
            changes = []
            for i, (a, b) in enumerate(zip(prior, current)):
                if a != b:
                    changes.append(dict(before=a, after=b, peers={
                        name: "before" if data[i] == a else "after" if data[i] == b else "other"
                        for name, data in peers.items()}))
            return changes
    return None


def peer_blocks(archive, prior):
    """The sweep elided agreement rows. Verify each expanded peer block before use."""
    blocks = {}
    for name, engine in archive["engines"].items():
        if name == "rattlen64" or engine["status"] != "block":
            continue
        peer = list(prior)
        overlay(peer, archive, name)
        if records_hash(peer) == engine["records_sha256"]:
            blocks[name] = peer
    return blocks


def reconstruct(archive, current, field):
    model = archive["engines"]["rattlen64"]
    prior = [r[:6] + (r[field], r[field]) for r in current]
    for diff in model.get("self_diffs", []):
        seq = diff["seq"]
        prior[seq - 1] = (seq, *diff["case"], 0, 0, 0,
                          int(diff["observed"], 16), int(diff["predicted"], 16))
    overlay(prior, archive, "rattlen64")
    return prior


def overlay(prior, archive, name):
    for diff in archive.get("disagreements", []):
        value = diff["values"][name]
        if not value or "seq" not in value or value["seq"] > len(prior):
            continue
        seq = value["seq"]
        prior[seq - 1] = (seq, *diff["case"], value["fail"],
                          *(int(value[k], 16) for k in ("expected", "observed", "aux", "detail")))


def observation(group, steps, rows):
    observe = group != "rsp" or (all(r[3:6] == (0, 0, 0) for r in rows)
                                 and any(r[6] or r[7] for r in rows))
    if observe:
        verdict = "observe-diffs" if any(r[6] != r[7] for r in rows) else "complete"
    else:
        verdict = "different" if any(r[3] or r[4] != r[5] for r in rows) else "matched"
    return dict(steps=steps, records=len(rows), records_sha256=records_hash(rows),
                mode_detected="observe" if observe else "normal", verdict=verdict)


def compare(case, archive, code, log, nonce):
    if code is None:
        return dict(status="host-timeout")
    if code != 0:
        return dict(status="runner-error")
    try:
        steps, rows = transport(log, nonce)
    except ValueError as exc:
        return dict(status="invalid-transport", detail=str(exc))
    if rows is None:
        return dict(status="step-limit", steps=steps)
    actual = observation(case["group"], steps, rows)
    baseline = case["baseline"]
    keys = sorted(k for k in actual if actual[k] != baseline[k])
    if "records_sha256" in keys:
        return dict(status="record-mismatch", fields=keys, actual=actual,
                    changes=localize(archive, rows))
    return dict(status="metadata-mismatch" if keys else "exact", fields=keys, actual=actual)


def summary(results):
    normalized = [(r["group"], r["profile"], r.get("actual", {}).get("records_sha256"))
                  for r in results]
    decoded = sum(r.get("actual", {}).get("records", 0) for r in results)
    changed = sum(len(r.get("changes") or []) for r in results)
    unresolved = [r for r in results if r.get("changes", []) is None]
    unknown = sum(r["actual"]["records"] for r in unresolved)
    return dict(profiles=len(results), statuses=Counter(r["status"] for r in results),
                normalized_sha256=digest(encode(normalized)),
                decoded=decoded, same_records=decoded - changed - unknown,
                changed_records=changed, unresolved_records=unknown,
                unlocalized_profiles=len(unresolved),
                exact_records=sum(r["actual"]["records"] for r in results if r["status"] == "exact"),
                changed_steps=sum("steps" in r.get("fields", []) for r in results))
