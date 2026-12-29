"""Pin 21 and 22 to the first and last words of adjacent I-cache lines."""
from check_margin import expected_kernel
from check_repeat import END
from ip2_kernel import check, verify_pair

KERNEL = expected_kernel(0x80001840, 0x8000183C)


def check_image(disassembly, rom):
    return check("tail", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("tail", check_image)
