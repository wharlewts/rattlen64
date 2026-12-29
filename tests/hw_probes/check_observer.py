"""Require byte identity with pad 0 except the relocated pre-store Cause read."""
from check_align import Checker
from check_repeat import END
from ip2_kernel import BASE, check, verify_pair


def expected_kernel():
    kernel = bytearray(Checker(0).KERNEL)
    before, after = 0x8000177C - BASE, 0x8000176C - BASE
    if kernel[before:before+4] != bytes.fromhex("40096800") or any(kernel[after:before]):
        raise ValueError("reference Cause instruction or padding changed")
    kernel[after:after+4] = kernel[before:before+4]
    kernel[before:before+4] = bytes(4)
    return bytes(kernel)


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    return check("observer", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("observer", check_image)
