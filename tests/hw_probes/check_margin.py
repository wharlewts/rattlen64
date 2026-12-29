"""Constrain every linked word to next_repeat except the 32 SP target immediates."""
import struct

import check_repeat
from ip2_kernel import check, verify_pair
from repeat_ip2 import BLOCKS


def expected_kernel(first_target=0x80001850, second_target=0x80001844):
    kernel = bytearray(check_repeat.KERNEL)
    for slot, tag in enumerate("".join(BLOCKS)):
        if tag == "-":
            continue
        target = first_target if tag in "AB" else second_target
        struct.pack_into(">I", kernel, 4 * (19 + slot * 6), 0x24B00000 | (target - 0x80001740))
    return bytes(kernel)


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    return check("margin", check_repeat.END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("margin", check_image)
