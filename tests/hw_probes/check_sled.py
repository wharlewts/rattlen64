"""Pin the fixed-PC sweep and every computed JR target."""
from check_post import expected_kernel
from ip2_kernel import BASE, check, verify_pair
import sled

END = 0x800018E8
KERNEL = expected_kernel(sled, True)


def check_image(disassembly, rom):
    return check("sled", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("sled", check_image)
