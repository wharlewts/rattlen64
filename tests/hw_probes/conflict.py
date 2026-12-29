"""Late MI and SP command conflicts. See docs/validation/github-interrupts.md.

Cases 1900–1903 cross the four initial mask/pending states with every
MI and SP command, in that order. Cases 1904–1907 reverse the nonzero
pairs. Cases 1908–1911 apply both conflicts with EXL set, varying IE
and IM2. No delivery is requested. Timing remains UNPINNED.

Bytes from least to most significant are initial state, late state, repeated
late state and CPU gates (IE, EXL, IM2 in bits 0, 1 and 2). Every state
sample follows 64 NOPs and reads MI mask, pending source then Cause.

Source-level predictions for the combined-command rows are frozen here.
Ares, N64_MiSTer and the original model use set/keep. CEN64 uses clear/clear
and disagrees on 54 of 116 words. A keep/keep rule disagrees on 22.
Exactly 52 words with neither conflict are common to all nine rules.
"""
from itertools import product

GROUP = (1912, 1900, [1] + [16] * 4 + [9] * 4 + [4] * 4)
MAGIC = 0x43464C31
# initial = 2 * mask + pending. Command indices mean idle, clear, set, both.
TRIALS = {}
for panel, actions in enumerate((tuple(product(range(4), repeat=2)),
                                 tuple(product(range(1, 4), repeat=2)), ((3, 3),) * 4)):
    for initial in range(4):
        for index, (mi, sp) in enumerate(actions):
            status = (2, 3, 0x402, 0x403)[index] if panel == 2 else 0
            TRIALS[1900 + 4 * panel + initial, index] = initial, mi, sp, panel == 1, status


def snapshot(mask, pending):
    """Six MI mask bits, SP pending and Cause.IP2 in ascending order."""
    return mask | (pending << 6) | ((pending & mask) << 7)


def prediction(key, mask_both="keep", source_both="keep"):
    initial, mi, sp, _, status = TRIALS[key]
    mask, pending = divmod(initial, 2)
    before = snapshot(mask, pending)
    apply = {"keep": lambda v: v, "set": lambda v: 1, "clear": lambda v: 0}
    mask = (mask, 0, 1, apply[mask_both](mask))[mi]
    pending = (pending, 0, 1, apply[source_both](pending))[sp]
    after = snapshot(mask, pending)
    gates = (status & 3) | (status >> 8)
    return before | (after << 8) | (after << 16) | (gates << 24)


EXPECTED = {(1912, 0): MAGIC}
EXPECTED.update({key: prediction(key) for key in TRIALS})


def score(words):
    """Count full-word errors separately for each conflict interpretation."""
    if words.keys() != EXPECTED.keys() or any(
            type(v) is not int or not 0 <= v < 2**32 for v in words.values()):
        raise ValueError("incomplete or invalid conflict run")
    if words[1912, 0] != MAGIC:
        raise ValueError("conflict signature mismatch")
    rules = ("set", "clear", "keep")
    counts = {f"{mi}_{sp}": sum(words[key] != prediction(key, mi, sp) for key in TRIALS)
              for mi, sp in product(rules, repeat=2)}
    controls = [k for k, (_, mi, sp, _, _) in TRIALS.items() if mi != 3 and sp != 3]
    return dict(trials=len(TRIALS), errors_by_mask_source=counts,
                context_errors=sum(bool((words[k] ^ EXPECTED[k]) & 0xFF0000FF) for k in TRIALS),
                late_drift=sum((words[k] >> 8) & 255 != (words[k] >> 16) & 255 for k in TRIALS),
                controls=len(controls), control_errors=sum(words[k] != EXPECTED[k] for k in controls))
