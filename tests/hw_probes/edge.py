"""Model-only predictions for synthetic COP1 boundaries, with FS and EV set.

The cancellation rule comes from crates/vr4300/src/cop1.rt (cancel_s/d).
The half-ulp product uses docs/experimental-mul-tininess.md. Earlier warm
observations in docs/window64.md do not validate this emulator profile.
Hardware discovery remains separate. These are raw words, no host floats.
"""

GROUP = (1087, 1050, [1, 16, 16, 24, 24, 16, 24])
EXPECTED = {(1087, 0): 0x0A00}


def records(cid):
    """Positive first, negative first. Within each sign use RN, RZ, RP, RM."""
    wide = cid in (1052, 1053, 1055)
    minimum = 0x0010000000000000 if wide else 0x00800000
    sign = 1 << (63 if wide else 31)
    if cid in (1050, 1052):  # Last value below the ADD cutoff
        values = [0, 0, minimum, sign | minimum] * 2
    elif cid in (1051, 1053):  # First value outside the empirical window
        values = [0, 0, 0, sign] * 2
    elif cid in (1054, 1055):  # MUL retains the product sign even on zero
        values = [0, 0, minimum, 0, sign, sign, sign, sign | minimum]
    else:
        raise ValueError(cid)
    for i, bits in enumerate(values):
        if wide:
            yield bits >> 32
        yield bits & 0xFFFFFFFF
        # The model sets both U/I causes and sticky flags on the tiny cases.
        flags = 0 if cid in (1051, 1053) else 0x300C
        yield 0x01000800 | flags | (i % 4)


EXPECTED.update({(cid, i): word for cid in range(1050, 1056) for i, word in enumerate(records(cid))})
