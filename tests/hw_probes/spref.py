"""Matched pre-loop DPC clock/status observer. No console I/O."""
from contextlib import contextmanager

import audit_pair
from audit_pair import require
from check_spref import Checker, GROUPS, matched
import margin_ip2
import physical
import repeat_ip2
import run
import swap_ip2
import tail_ip2

MODULES = (repeat_ip2, swap_ip2, margin_ip2, tail_ip2)
PHASES = (0, 3, 6)


def layout(panel):
    module = MODULES[panel]
    first = 3100 + 20*panel
    prior = min(module.EXPECTED)[0]
    header = first+12
    expected = {(header, i): module.EXPECTED[prior+12, 0] if i == 0 else 0 for i in range(8)}
    expected.update({(cid-prior+first, col): value for (cid, col), value in module.EXPECTED.items()
                     if cid != prior+12})
    return (header, first, [8] + [10]*12), expected


def schedule(panel):
    module = MODULES[panel]
    prior = min(module.EXPECTED)[0]
    return [module.trial(prior+j//10, j%10) for j in range(120)]


@contextmanager
def registered(groups=GROUPS, checker=Checker, command=None):
    """Two equal-layout arms deliberately share case IDs and guest expectations."""
    saved, platform = physical.cases, run.PLATFORM
    words = {k: v for p in range(4) for k, v in layout(p)[1].items()}
    require(not set(groups).intersection(run.GROUPS) and not set(groups).intersection(physical.CHECKS)
            and not set(groups).intersection(run.CHECKPOINTS) and not words.keys() & run.EXPECTED.keys(),
            "spref profile collision")

    def cases(group, discovery=False):
        if group not in groups:
            return saved(group, discovery)
        require(discovery, "SP reference requires discovery")
        rows = saved(group, discovery)
        for i, row in enumerate(rows):
            if 1 <= i <= 7:
                row["expected_spec"] = "raw reference sample, zero detail placeholder"
            row["replay_cmd"] = 'python3 -B tests/hw_probes/spref_model.py model "$BUNDLES" "$P0" "$P3" "$P6"'
            if command is not None:
                row["replay_cmd"] = command
            elif groups.index(group) >= 8:
                row["replay_cmd"] += " --followup"
        return rows

    try:
        for index, group in enumerate(groups):
            run.GROUPS[group] = layout(index%8//2)[0]
            run.CHECKPOINTS[group] = (48,)
            physical.CHECKS[group] = checker(index)
        run.EXPECTED.update(words)
        physical.cases = cases
        run.PLATFORM = (*platform, *groups)
        yield
    finally:
        physical.cases, run.PLATFORM = saved, platform
        for group in groups:
            del run.GROUPS[group], run.CHECKPOINTS[group], physical.CHECKS[group]
        for key in words:
            del run.EXPECTED[key]


def build(root, reference, license_file, groups=GROUPS, match=matched):
    root.mkdir(parents=True)
    for group in groups:
        physical.build_pair(group, reference, license_file, root/group, discovery=True)
    images(root, groups, match)


def images(root, groups=GROUPS, match=matched):
    result = {}
    for i, group in enumerate(groups):
        bundle = root/group
        info = audit_pair.read(bundle/"bundle_manifest.json")
        require(info["discovery"] is True, "missing discovery flag")
        for silent in (False, True):
            name = group + ("-silent" if silent else "")
            rom = (bundle/(name+".z64")).read_bytes()
            metadata = info["profiles"][name]
            audit_pair.validate_rom(rom, metadata, group)
            require(metadata["address"] == 0x80000690, "wrong code address")
            require(audit_pair.read(bundle/(name+".json")) == physical.cases(group, True), "wrong cases")
            result[i, silent] = rom
            if i % 2:
                match(result[i-1, silent][0x1960:], rom[0x1960:])
    return result


def deltas(words, bits):
    return tuple((b-a) % (1 << bits) for a, b in zip(words, words[1:]))


def prediction(k):
    """Relative CPU residue k mod 3 and Count half-period k mod 2."""
    now = k
    counts, ticks = [k//2], []
    for pad in (2, 3, 2):
        now += 1
        now += (now % 3 == 1) + 21
        ticks.append(now*2//3)
        now += 1+pad
        counts.append(now//2)
    return deltas(counts, 32), deltas(ticks, 24)


def reference(raw, status):
    require(len(raw) == 7 and all(type(w) is int and 0 <= w < 2**32 for w in raw), "invalid reference")
    ctrs, dp = raw[::2], raw[1::2]
    counts = deltas(ctrs, 32)
    clk = None if status else deltas(dp, 24)
    classes = [k for k in range(6) if prediction(k)[0] == counts and (status or prediction(k)[1] == clk)]
    if status:
        valid = len(set(dp)) == 1 and dp[0] < 2048 and dp[0] & 0x7F7 == 0x80
    else:
        valid = max(dp) < 2**24 and all(clk)
    return dict(counts=counts, clock=clk, classes=classes if valid else [], valid=bool(valid and classes))


def decode(index, words):
    panel = index%8//2
    (header, first, _), expected = layout(panel)
    require(words.keys() == expected.keys() and words[header, 0] == expected[header, 0],
            "wrong reference inventory or signature")
    raw = [words[header, i] for i in range(1, 8)]
    observations, bad, controls = [], [], []
    for j, (gap, action) in enumerate(schedule(panel)):
        key = first+j//10, j%10
        value = words[key]
        require(type(value) is int and 0 <= value < 2**32, "invalid resident word")
        if (value ^ expected[key]) & ~repeat_ip2.IP2:
            bad.append(j)
        if (action < 2 or gap in (16, 24)) and value != expected[key] ^ (repeat_ip2.IP2 if gap == 16 else 0):
            controls.append(j)
        observations.append(value)
    return dict(raw=raw, reference=reference(raw, index%2), observations=observations,
                bad_context=bad, bad_controls=controls)
