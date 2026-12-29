"""Exhaustive MI_INTR_MASK readback with CPU IE off.

SDK 5.2 rcp.h lines 452–480 define the six command pairs. The opening
paragraph at https://n64brew.dev/wiki/MIPS_Interface predicts preservation
when clear and set are both written. Test KSEG1 word accesses only.
No interrupt delivery, pending-source or timing conclusion follows.

2200 records completion magic OR cleanup mask, Status before and after,
then the number of failing state/command combinations in the sweep.
2201–04 use initial masks 0, 63, 21 and 42. Rows 0–2 clear all, set all
or conflict on all lanes. Rows 3–8 conflict on one lane, SP through DP.
Rows 9–14 also invert the other five lanes. From low to high, readback
words contain the repeated mask, first mask, initial readback (six bits
each) and 12-bit command.

2205–12 cover initial masks 0 through 63, eight per case. Each tests every
12-bit command in order of six-bit clear field then six-bit set field, with
the set field changing fastest. Reinitialize and check the starting mask
before every command. Compare the first and repeated result separately
against the lane rule. A success word holds count << 18 and sum of first
results. The sum is a cross-check. Every individual disagreement sets
bit 31 and retains the first failing tuple for that initial mask.
"""
GROUP = (2200, 2201, [4] + [15]*4 + [8]*8)
STARTS = (0, 63, 21, 42)
CONTROL = (0x4D410000, 0x34000000, 0x34000000, 0)


def commands(initial):
    flip = sum((1 if initial & (1 << lane) else 2) << (2*lane) for lane in range(6))
    both = [3 << (2*lane) for lane in range(6)]
    return [0x555, 0xAAA, 0xFFF, *both, *(flip | pair for pair in both)]


def apply(initial, command, both="keep"):
    result = 0
    for lane in range(6):
        old = initial >> lane & 1
        conflict = {"keep": old, "set": 1, "clear": 0}[both]
        value = (old, 0, 1, conflict)[(command >> (2*lane)) & 3]
        result |= value << lane
    return result


def raw(initial, command, both="keep"):
    mask = apply(initial, command, both)
    return command << 18 | initial << 12 | mask << 6 | mask


def unpack(word):
    return dict(command=word >> 18 & 4095, initial=word >> 12 & 63,
                first=word >> 6 & 63, repeated=word & 63)


def success(initial):
    # For each lane, 1024 commands set it, 1024 clear it, and 2048 keep it.
    return (4096 << 18) | (1024*63 + 2048*initial)


EXPECTED = {(2200, i): v for i, v in enumerate(CONTROL)}
EXPECTED.update({(cid, i): raw(initial, cmd) for cid, initial in enumerate(STARTS, 2201)
                 for i, cmd in enumerate(commands(initial))})
EXPECTED.update({(2205 + mask//8, mask % 8): success(mask) for mask in range(64)})


def diagnose(words):
    """Decode a single discovery run and score the three uniform lane rules."""
    if words.keys() != EXPECTED.keys() or any(
            type(v) is not int or not 0 <= v < 2**32 for v in words.values()):
        raise ValueError("incomplete or invalid mask sweep")
    errors = words[2200, 3]
    if any(words[2200, i] != CONTROL[i] for i in range(3)):
        raise ValueError("mask sweep did not complete with IE off and masks clear")
    first = []
    for initial in range(64):
        word = words[2205 + initial//8, initial % 8]
        if word == success(initial):
            continue
        if word >> 30 != 2:
            raise ValueError("unrecognized sweep count or failure word")
        fields = unpack(word)
        expected = apply(initial, fields["command"])
        if (fields["initial"], fields["first"], fields["repeated"]) == (initial, expected, expected):
            raise ValueError("failure word has no discrepancy")
        first.append(dict(start=initial, expected=expected, **fields))
    if not len(first) <= errors <= 4096*len(first):
        raise ValueError("sweep error count inconsistent with failing states")
    controls = {rule: sum(words[cid, i] != raw(start, cmd, rule)
                          for cid, start in enumerate(STARTS, 2201)
                          for i, cmd in enumerate(commands(start)))
                for rule in ("keep", "set", "clear")}
    return dict(commands=64*4096, errors=errors, first_by_state=first, raw_errors=controls)
