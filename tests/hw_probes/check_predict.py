"""Check the held placement and all DP setup, poll and cleanup words."""
import predict
from check_edges import expected_kernel
from ip2_kernel import BASE, check, verify_pair

END = 0x80001830
KERNEL = expected_kernel(predict, True)


def check_image(disassembly, rom):
    return check("predict", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("predict", check_image)
