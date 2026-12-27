"""Check isolated ares decoder branches and the CEN64 cycle wrapper.

Supply external checkouts. The probe validates the original file hashes and
builds only in a temporary directory. No guest, bus, JIT or full pipeline runs.
"""

import argparse
import hashlib
import subprocess
import tempfile
from pathlib import Path

FILES = {
    "cen64/vr4300/cp0.c": "c5ee4a93d4d9159a270acb9641e6ece427319fb5a096abd81ac5798a91d2530a",
    "cen64/vr4300/icache.h": "fb8b7dcce1258f227db72a705ef562c24a486bf9c59406388ea4c68ef4855aa1",
    "cen64/vr4300/icache.c": "636201b4bf6f5734494d30ea81bafb7679e439da1fb4c4d8d80e231f79e5767b",
    "ares/ares/n64/cpu/interpreter.cpp": "63ed8bb4a58dc910f7cb79d654c4437532467f84738bfee69225155a6592b492",
    "ares/ares/n64/cpu/interpreter-cop2.cpp": "e14060aeaef3ba40dc9443655bde6e1f6490f851eec5700aa411cf6bb48dc963",
    "ares/ares/n64/cpu/recompiler-ipu.cpp": "805eaf215bd07fabe167bd6f8ecaf618daa09f68ce04c78a5937cd549647aae4",
    "cen64/vr4300/cpu.c": "f76f23916391930cab1ed3ca310a1b1a65bc4189c5c5ccffb844b4ea27022b5a",
    "cen64/vr4300/opcodes_priv.h": "7bd62cf8243371337e2e1fa328dd87bf0bbb3d0bbbe73b8602d23ef2a752f4b4",
}


def inputs(ares, cen64):
    sources = {}
    for name, digest in FILES.items():
        repo, rel = name.split("/", 1)
        path = (ares if repo == "ares" else cen64) / rel
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"wrong revision or modified source: {path}")
        sources[name] = data.decode()
    return sources


def read(body, a, b):
    return "\n".join(body.splitlines()[a - 1 : b]) + "\n"


def compile_probe(src):
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "probe"
        subprocess.run(
            ["g++", "-x", "c++", "-std=c++20", "-Wall", "-Werror", "-o", str(p), "-"],
            input=src,
            cwd=t,
            timeout=60,
            text=True,
            check=True,
        )
        subprocess.run([p], check=True, cwd=t, timeout=10)


def check_cop2(sources):
    i = sources["ares/ares/n64/cpu/interpreter.cpp"]
    c = sources["ares/ares/n64/cpu/interpreter-cop2.cpp"]
    jit = sources["ares/ares/n64/cpu/recompiler-ipu.cpp"]
    ops = sources["cen64/vr4300/opcodes_priv.h"]
    for op in ("LWC2", "LDC2", "SWC2", "SDC2"):
        if f"VR4300_BUILD_OP({op}, INVALID," not in ops:
            raise ValueError(f"unexpected CEN64 handler for {op}")
    # Keep the original macros, primary decoder header and four cases, then
    # close the switch and method before appending the secondary decoder.
    main = "".join(read(i, k, k) for k in [78, 82, 86, 90])
    if main.count("jp(") != 4:
        raise ValueError("unexpected interpreter dispatch")
    for k in [1002, 1035, 1071, 1104]:
        if "callf(&CPU::COP2INVALID)" not in read(jit, k, k):
            raise ValueError("unexpected JIT dispatch")
    compile_probe(
        """
#include <cassert>
#include <cstdint>
#include <cstdio>
using u8 = uint8_t;
using u32 = uint32_t;
using s32 = int32_t;
struct r64 {
    uint64_t u64;
};
using cr64 = const r64;
struct CPU {
    struct {
        struct {
            struct {
                bool coprocessor2;
            } enable;
        } status;
    } scc;
    struct {
        uint64_t latch;
    } cop2;
    struct {
        r64 r[32];
    } ipu;
    struct Exception {
        int type;
        void coprocessor2() { type = 2; }
        void reservedInstructionCop2() { type = 1; }
    } exception;
    void decoderEXECUTE(u32);
    void decoderCOP2(u32);
    void COP2INVALID();
    void MFC2(r64 &, u8);
    void DMFC2(r64 &, u8);
    void CFC2(r64 &, u8);
    void MTC2(cr64 &, u8);
    void DMTC2(cr64 &, u8);
    void CTC2(cr64 &, u8);
};
"""
        + c
        + read(i, 1, 27)
        + main
        + "\n}}\n"
        + read(i, 375, 385)
        + """
int main() {
    int transfer = 0, invalid = 0, unavailable = 0;
    const uint64_t seed = 0x1234567881234567ULL;
    const uint64_t data = 0xaabbccddeeff0011ULL;
    for (unsigned cu = 0; cu < 2; cu++)
        for (unsigned op = 0x32; op <= 0x3e; op += 4)
            for (unsigned rs = 0; rs < 32; rs++) {
                CPU cpu{};
                cpu.scc.status.enable.coprocessor2 = cu;
                cpu.cop2.latch = seed;
                cpu.ipu.r[9].u64 = data;
                cpu.decoderEXECUTE((op << 26) | (rs << 21) | (9 << 16));
                bool rd = rs < 3, wr = rs >= 4 && rs <= 6;
                int fault = !cu ? 2 : (!rd && !wr);
                assert(cpu.exception.type == fault);
                assert(cpu.ipu.r[9].u64 ==
                       (cu && rd ? (rs == 1 ? seed : 0xffffffff81234567ULL) : data));
                assert(cpu.cop2.latch == (cu && wr ? data : seed));
                if (fault == 2)
                    unavailable++;
                else if (fault)
                    invalid++;
                else
                    transfer++;
            }
    printf("ares isolated branches transfer=%d invalid=%d unavailable=%d\\n", transfer,
           invalid, unavailable);
}
"""
    )


def check_timer(sources):
    # Replace the inner pipeline with a call counter. This isolates the
    # divider and Compare logic during a stall from all instruction effects.
    compile_probe(
        """
#include <cassert>
#include <cstdint>
#include <cstdio>
enum { VR4300_CP0_REGISTER_COUNT, VR4300_CP0_REGISTER_COMPARE, VR4300_CP0_REGISTER_CAUSE };
struct vr4300_pipeline {
    unsigned cycles_to_stall;
};
struct vr4300 {
    vr4300_pipeline pipeline;
    uint64_t regs[3];
    int calls;
};
void vr4300_cycle_(vr4300 *cpu) { ++cpu->calls; }
"""
        + read(sources["cen64/vr4300/cpu.c"], 27, 45)
        + """
int main() {
    for (unsigned stall = 0; stall < 9; stall++)
        for (unsigned phase = 0; phase <= 1; phase++) {
            vr4300 cpu{};
            cpu.pipeline.cycles_to_stall = stall;
            cpu.regs[0] = phase;
            cpu.regs[1] = 2;
            for (unsigned step = 1; step <= 10; step++) {
                vr4300_cycle(&cpu);
                assert(cpu.regs[0] == step + phase);
                assert(cpu.calls == (step > stall ? int(step - stall) : 0));
                assert(bool(cpu.regs[2] & 0x8000) == (step + phase >= 5));
            }
        }
    puts("CEN64 stalled timer checks=180");
}
"""
    )


def check_count_writes(sources):
    # Use a separate CPU for each zero-delay write/read pair. The execution
    # latch is sampled before any subsequent cycle or exception processing.
    cp0 = sources["cen64/vr4300/cp0.c"]
    compile_probe(
        """
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#define GET_RT(iw) (((iw) >> 16) & 31)
#define GET_RD(iw) (((iw) >> 11) & 31)
enum {
    VR4300_REGISTER_CP0_0 = 0,
    VR4300_CP0_REGISTER_COUNT = 9,
    VR4300_CP0_REGISTER_COMPARE = 11,
    VR4300_CP0_REGISTER_STATUS = 12,
    VR4300_CP0_REGISTER_CAUSE = 13,
    VR4300_CP0_REGISTER_PRID = 15,
    VR4300_CP0_REGISTER_RANDOM = 1,
    VR4300_CP0_REGISTER_WIRED = 6
};
struct vr4300_icrf_latch {
    struct {
        uint64_t pc;
    } common;
    int segment;
};
struct vr4300_exdc_latch {
    uint64_t result;
    unsigned dest;
    int segment;
};
struct vr4300 {
    uint64_t regs[32];
    struct {
        vr4300_exdc_latch exdc_latch;
        vr4300_icrf_latch icrf_latch;
    } pipeline;
};
int get_segment(uint64_t, uint64_t) { std::abort(); }
int get_default_segment() { std::abort(); }
"""
        + read(cp0, 16, 118)
        + read(cp0, 162, 191)
        + read(cp0, 195, 227)
        + """
int main() {
    const unsigned iw = (5u << 16) | (9u << 11);
    const uint32_t expected[] = {0, 0xc0000000, 0, 0xc0000000};
    for (unsigned i = 0; i < 4; i++) {
        const uint32_t input = i << 30;
        vr4300 cpu{};
        VR4300_MTC0(&cpu, iw, 0, input);
        VR4300_DMFC0(&cpu, iw, 0, 0);
        auto narrow = cpu.pipeline.exdc_latch.result;
        assert(narrow == expected[i]);
        cpu = {};
        VR4300_DMTC0(&cpu, iw, 0, input);
        VR4300_DMFC0(&cpu, iw, 0, 0);
        assert(cpu.pipeline.exdc_latch.result == input);
        VR4300_MFC0(&cpu, iw, 0, 0);
        assert(cpu.pipeline.exdc_latch.result == uint64_t(int32_t(input)));
        printf("CEN64 COUNT input=%08X MTC0=%08X DMTC0=%08X\\n", input, uint32_t(narrow),
               input);
    }
}
"""
    )


def check_icache(sources):
    # Repeat the four tag operations in icache_probe.vhd with a direct segment
    # mapping. No fetch timing, pipeline or CPU command decode participates.
    compile_probe(
        "#include <cassert>\n#include <cstdint>\n#include <cstdio>\n#include <cstring>\n"
        + read(sources["cen64/vr4300/icache.h"], 15, 22)
        + read(sources["cen64/vr4300/icache.c"], 27, 120)
        + """
int main() {
    const uint32_t line = 0x80000B40;
    const uint32_t address[] = {line + 32, line, line + 16384, line + 16384};
    const bool expected[] = {true, false, true, false};
    for (int i = 0; i < 4; i++) {
        vr4300_icache cache{};
        vr4300_icache_set_taglo(&cache, line, 0x80);
        assert(vr4300_icache_probe(&cache, line, 0xB40));
        if (i == 3)
            vr4300_icache_invalidate(&cache, address[i]);
        else
            vr4300_icache_invalidate_hit(&cache, address[i], address[i] & 0x1fffffff);
        bool hit = vr4300_icache_probe(&cache, line, 0xB40) != nullptr;
        assert(hit == expected[i]);
        printf("CEN64 TAG %d %08X %d\\n", i == 3 ? 0 : 16, address[i], hit);
    }
}
"""
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ares", type=Path, required=True)
    parser.add_argument("--cen64", type=Path, required=True)
    args = parser.parse_args()
    sources = inputs(args.ares, args.cen64)
    check_cop2(sources)
    check_timer(sources)
    check_icache(sources)
    check_count_writes(sources)
