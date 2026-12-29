"""Pin the serialized INFO variant of the SI marker kernel."""
from check_marker import check_kernel, check_pair, kernel

KERNEL = kernel(True)


def check_image(disassembly, rom):
    return check_kernel(disassembly, rom, KERNEL)


if __name__ == "__main__":
    check_pair("next_markdma", KERNEL)
