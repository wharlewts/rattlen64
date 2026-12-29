"""Validate complete resident sweep including the previous next_edges trials."""
import struct

import check_edges
from ip2_kernel import BASE, check, verify_pair
import post

END = 0x800042E8


def expected_kernel(profile, jump):
    words = [0x27BDFFF0, 0xFFB00000, 0x03E0C825, 0x3C08A404, 0x3C0CA430,
             0x34090555, 0xAD89000C]
    words.extend([0x3C0F534C, 0x35EF4431] if jump else [0x3C0F504F, 0x35EF5331])
    words.append(0xAC8F0000)
    for gap in profile.GAPS:
        address = profile.START if jump else profile.STARTS[gap]
        words.extend([0x3C058000, 0x34A50000 | (address & 0xFFFF), 0x0C000280,
                      0x24B00000 | (340 - 4 * gap)])
    words.extend([0x34090555, 0xAD89000C, 0x34090008, 0xAD090010,
                  0xDFB00000, 0x03200008, 0x27BD0010])
    words.extend([0] * (0x270 // 4 - len(words)))
    words.extend(0xBCB40000 + offset for offset in range(0, 448, 32))
    words.extend([0x03E00008, 0xF])
    words.extend([0] * (0x370 // 4 - len(words)))
    # Reuse the four even rows from the original transition dispatch.
    prior = check_edges.dispatch(post.ACTIONS)
    words.append(prior[0])
    for action in range(4):
        start = 1 + action * 24
        words.extend([0x0C000240, *prior[start+1:start+12]])
    words.extend(prior[-2:])
    trials = [(profile.START, 64)] if jump else sorted((a, g) for g, a in profile.STARTS.items())
    for address, gap in trials:
        words.extend([0] * ((address - BASE) // 4 - len(words)))
        body = check_edges.trial(gap, 8)
        if jump:
            body[19] = 0x02000008  # JR s0, next word is its NOP slot
        words.extend(body)
    return struct.pack(f">{len(words)}I", *words)


KERNEL = expected_kernel(post, False)


def check_image(disassembly, rom):
    return check("post", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("post", check_image)
