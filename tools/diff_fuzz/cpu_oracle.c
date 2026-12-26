/* Independent 64-bit VR4300i CPU C reference oracle for Track 3.
 * Semantics match NEC VR4300 User's Manual (Big-Endian) and ares/ares/n64/cpu/interpreter-ipu.cpp.
 * Compile with: gcc -O2 cpu_oracle.c -o cpu_oracle
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static uint64_t sext32(uint32_t v) { return (uint64_t)(int64_t)(int32_t)v; }
static uint64_t sext16(uint16_t v) { return (uint64_t)(int64_t)(int16_t)v; }

static uint32_t be_read_u32(const uint8_t *m, unsigned off) {
    return ((uint32_t)m[off] << 24) | ((uint32_t)m[off + 1] << 16)
         | ((uint32_t)m[off + 2] << 8) | (uint32_t)m[off + 3];
}

static uint64_t be_read_u64(const uint8_t *m, unsigned off) {
    return ((uint64_t)be_read_u32(m, off) << 32) | (uint64_t)be_read_u32(m, off + 4);
}

static void be_write_u64(uint8_t *m, unsigned off, uint64_t v) {
    for (int i = 0; i < 8; i++) m[off + i] = (uint8_t)(v >> (56 - i * 8));
}

int main(void) {
    char op[32];
    while (scanf("%31s", op) == 1) {
        if (strcmp(op, "lwl") == 0 || strcmp(op, "lwr") == 0 ||
            strcmp(op, "ldl") == 0 || strcmp(op, "ldr") == 0) {
            unsigned align, rt_reg;
            uint64_t mem0, mem1, rt_init;
            if (scanf("%u %" SCNx64 " %" SCNx64 " %" SCNx64 " %u",
                      &align, &mem0, &mem1, &rt_init, &rt_reg) != 5) return 1;
            uint8_t mem[16];
            be_write_u64(mem, 0, mem0);
            be_write_u64(mem, 8, mem1);
            uint64_t out = rt_init;
            if (rt_reg == 0) {
                out = 0;
            } else if (strcmp(op, "lwl") == 0) {
                uint32_t word = be_read_u32(mem, align & ~3u);
                uint32_t d = (uint32_t)rt_init;
                switch (align & 3u) {
                    case 0: d = word; break;
                    case 1: d = (d & 0x000000FFu) | (word << 8); break;
                    case 2: d = (d & 0x0000FFFFu) | (word << 16); break;
                    case 3: d = (d & 0x00FFFFFFu) | (word << 24); break;
                }
                out = sext32(d);
            } else if (strcmp(op, "lwr") == 0) {
                /* ares interpreter-ipu.cpp:583-615 (big-endian VR4300i hardware):
                 * preserves upper 32 bits of rt when (addr & 3) != 3; sign-extends only at (addr & 3) == 3!
                 */
                uint32_t word = be_read_u32(mem, align & ~3u);
                uint32_t d = (uint32_t)rt_init;
                uint64_t upper = rt_init & 0xFFFFFFFF00000000ull;
                int sext = 0;
                switch (align & 3u) {
                    case 0: d = (d & 0xFFFFFF00u) | (word >> 24); sext = 0; break;
                    case 1: d = (d & 0xFFFF0000u) | (word >> 16); sext = 0; break;
                    case 2: d = (d & 0xFF000000u) | (word >> 8);  sext = 0; break;
                    case 3: d = word; sext = 1; break;
                }
                out = sext ? sext32(d) : (upper | (uint64_t)d);
            } else if (strcmp(op, "ldl") == 0) {
                uint64_t dw = be_read_u64(mem, align & ~7u);
                unsigned n = align & 7u;
                if (n == 0) out = dw;
                else {
                    unsigned sh = n * 8u;
                    uint64_t mask = (1ull << sh) - 1ull;
                    out = (dw << sh) | (rt_init & mask);
                }
            } else { /* ldr */
                uint64_t dw = be_read_u64(mem, align & ~7u);
                unsigned n = align & 7u;
                if (n == 7) out = dw;
                else {
                    unsigned sh = (7u - n) * 8u;
                    unsigned keep = (n + 1u) * 8u;
                    uint64_t mask = ~((1ull << keep) - 1ull);
                    out = (rt_init & mask) | (dw >> sh);
                }
            }
            printf("%016" PRIx64 "\n", out);
        } else if (strcmp(op, "swl") == 0 || strcmp(op, "swr") == 0 ||
                   strcmp(op, "sdl") == 0 || strcmp(op, "sdr") == 0) {
            unsigned align;
            uint64_t mem0, mem1, val;
            if (scanf("%u %" SCNx64 " %" SCNx64 " %" SCNx64,
                      &align, &mem0, &mem1, &val) != 4) return 1;
            uint8_t mem[16];
            be_write_u64(mem, 0, mem0);
            be_write_u64(mem, 8, mem1);
            if (strcmp(op, "swl") == 0) {
                unsigned base = align & ~3u;
                unsigned n = align & 3u;
                uint32_t v = (uint32_t)val;
                for (unsigned k = 0; k < 4u - n; k++)
                    mem[base + n + k] = (uint8_t)(v >> (24u - k * 8u));
            } else if (strcmp(op, "swr") == 0) {
                unsigned base = align & ~3u;
                unsigned n = align & 3u;
                uint32_t v = (uint32_t)val;
                for (unsigned k = 0; k <= n; k++)
                    mem[base + n - k] = (uint8_t)(v >> (k * 8u));
            } else if (strcmp(op, "sdl") == 0) {
                unsigned base = align & ~7u;
                unsigned n = align & 7u;
                for (unsigned k = 0; k < 8u - n; k++)
                    mem[base + n + k] = (uint8_t)(val >> (56u - k * 8u));
            } else { /* sdr */
                unsigned base = align & ~7u;
                unsigned n = align & 7u;
                for (unsigned k = 0; k <= n; k++)
                    mem[base + n - k] = (uint8_t)(val >> (k * 8u));
            }
            printf("%016" PRIx64 " %016" PRIx64 "\n", be_read_u64(mem, 0), be_read_u64(mem, 8));
        } else if (strcmp(op, "daddiu") == 0 || strcmp(op, "daddi") == 0) {
            uint64_t rs, rt_init;
            unsigned imm;
            if (scanf("%" SCNx64 " %x %" SCNx64, &rs, &imm, &rt_init) != 3) return 1;
            uint64_t se = sext16((uint16_t)imm);
            uint64_t sum = rs + se;
            unsigned exc = 0;
            uint64_t out = sum;
            if (strcmp(op, "daddi") == 0) {
                if (((rs ^ sum) & (se ^ sum) & 0x8000000000000000ull) != 0) {
                    exc = 12;
                    out = rt_init;
                }
            }
            printf("%016" PRIx64 " %u\n", out, exc);
        } else if (strcmp(op, "dadd") == 0 || strcmp(op, "daddu") == 0 ||
                   strcmp(op, "dsub") == 0 || strcmp(op, "dsubu") == 0) {
            uint64_t rs, rt, rd_init;
            if (scanf("%" SCNx64 " %" SCNx64 " %" SCNx64, &rs, &rt, &rd_init) != 3) return 1;
            unsigned exc = 0;
            uint64_t out;
            if (strcmp(op, "daddu") == 0) {
                out = rs + rt;
            } else if (strcmp(op, "dsubu") == 0) {
                out = rs - rt;
            } else if (strcmp(op, "dadd") == 0) {
                uint64_t sum = rs + rt;
                if (((rs ^ sum) & (rt ^ sum) & 0x8000000000000000ull) != 0) { exc = 12; out = rd_init; }
                else out = sum;
            } else {
                uint64_t diff = rs - rt;
                if (((rs ^ rt) & (rs ^ diff) & 0x8000000000000000ull) != 0) { exc = 12; out = rd_init; }
                else out = diff;
            }
            printf("%016" PRIx64 " %u\n", out, exc);
        } else if (strcmp(op, "dsll") == 0 || strcmp(op, "dsrl") == 0 || strcmp(op, "dsra") == 0 ||
                   strcmp(op, "dsll32") == 0 || strcmp(op, "dsrl32") == 0 || strcmp(op, "dsra32") == 0 ||
                   strcmp(op, "sll") == 0 || strcmp(op, "srl") == 0 || strcmp(op, "sra") == 0) {
            uint64_t rt; unsigned sa;
            if (scanf("%" SCNx64 " %u", &rt, &sa) != 2) return 1;
            sa &= 31u;
            uint64_t out = 0;
            if (strcmp(op, "dsll") == 0) out = rt << sa;
            else if (strcmp(op, "dsrl") == 0) out = rt >> sa;
            else if (strcmp(op, "dsra") == 0) out = (uint64_t)((int64_t)rt >> sa);
            else if (strcmp(op, "dsll32") == 0) out = rt << (sa + 32u);
            else if (strcmp(op, "dsrl32") == 0) out = rt >> (sa + 32u);
            else if (strcmp(op, "dsra32") == 0) out = (uint64_t)((int64_t)rt >> (sa + 32u));
            else if (strcmp(op, "sll") == 0) out = sext32(((uint32_t)rt) << sa);
            else if (strcmp(op, "srl") == 0) out = sext32(((uint32_t)rt) >> sa);
            else out = sext32((uint32_t)((int64_t)rt >> sa)); /* VR4300i hardware SRA */
            printf("%016" PRIx64 "\n", out);
        } else if (strcmp(op, "dsllv") == 0 || strcmp(op, "dsrlv") == 0 || strcmp(op, "dsrav") == 0 ||
                   strcmp(op, "sllv") == 0 || strcmp(op, "srlv") == 0 || strcmp(op, "srav") == 0) {
            uint64_t rs, rt;
            if (scanf("%" SCNx64 " %" SCNx64, &rs, &rt) != 2) return 1;
            unsigned v5 = (unsigned)(rs & 31u);
            unsigned v6 = (unsigned)(rs & 63u);
            uint64_t out = 0;
            if (strcmp(op, "dsllv") == 0) out = rt << v6;
            else if (strcmp(op, "dsrlv") == 0) out = rt >> v6;
            else if (strcmp(op, "dsrav") == 0) out = (uint64_t)((int64_t)rt >> v6);
            else if (strcmp(op, "sllv") == 0) out = sext32(((uint32_t)rt) << v5);
            else if (strcmp(op, "srlv") == 0) out = sext32(((uint32_t)rt) >> v5);
            else out = sext32((uint32_t)((int64_t)rt >> v5)); /* VR4300i hardware SRAV */
            printf("%016" PRIx64 "\n", out);
        } else if (strcmp(op, "dmult") == 0 || strcmp(op, "dmultu") == 0 ||
                   strcmp(op, "ddiv") == 0 || strcmp(op, "ddivu") == 0 ||
                   strcmp(op, "mult") == 0 || strcmp(op, "multu") == 0 ||
                   strcmp(op, "div") == 0 || strcmp(op, "divu") == 0) {
            uint64_t rs, rt;
            if (scanf("%" SCNx64 " %" SCNx64, &rs, &rt) != 2) return 1;
            uint64_t hi = 0, lo = 0;
            if (strcmp(op, "dmult") == 0) {
                __int128 p = (__int128)(int64_t)rs * (__int128)(int64_t)rt;
                lo = (uint64_t)p;
                hi = (uint64_t)((unsigned __int128)p >> 64);
            } else if (strcmp(op, "dmultu") == 0) {
                unsigned __int128 p = (unsigned __int128)rs * (unsigned __int128)rt;
                lo = (uint64_t)p;
                hi = (uint64_t)(p >> 64);
            } else if (strcmp(op, "ddiv") == 0) {
                if (rt == 0) {
                    lo = ((int64_t)rs < 0) ? 1ull : 0xFFFFFFFFFFFFFFFFull;
                    hi = rs;
                } else if (rs == 0x8000000000000000ull && rt == 0xFFFFFFFFFFFFFFFFull) {
                    lo = rs;
                    hi = 0;
                } else {
                    lo = (uint64_t)((int64_t)rs / (int64_t)rt);
                    hi = (uint64_t)((int64_t)rs % (int64_t)rt);
                }
            } else if (strcmp(op, "ddivu") == 0) {
                if (rt == 0) {
                    lo = 0xFFFFFFFFFFFFFFFFull;
                    hi = rs;
                } else {
                    lo = rs / rt;
                    hi = rs % rt;
                }
            } else if (strcmp(op, "mult") == 0) {
                int64_t a = (int64_t)rs;
                int64_t b = ((int64_t)(rt << 29)) >> 29;
                uint64_t p = (uint64_t)(a * b);
                lo = sext32((uint32_t)p);
                hi = sext32((uint32_t)(p >> 32));
            } else if (strcmp(op, "multu") == 0) {
                uint64_t p = (uint64_t)(uint32_t)rs * (uint64_t)(uint32_t)rt;
                lo = sext32((uint32_t)p);
                hi = sext32((uint32_t)(p >> 32));
            } else if (strcmp(op, "div") == 0) {
                int32_t a = (int32_t)(uint32_t)rs;
                int32_t b = (int32_t)(uint32_t)rt;
                if (b == 0) {
                    lo = (a < 0) ? 1ull : 0xFFFFFFFFFFFFFFFFull;
                    hi = sext32((uint32_t)a);
                } else if (a == INT32_MIN && b == -1) {
                    lo = sext32(0x80000000u);
                    hi = 0;
                } else {
                    lo = sext32((uint32_t)(a / b));
                    hi = sext32((uint32_t)(a % b));
                }
            } else { /* divu */
                uint32_t a = (uint32_t)rs;
                uint32_t b = (uint32_t)rt;
                if (b == 0) {
                    lo = 0xFFFFFFFFFFFFFFFFull;
                    hi = sext32(a);
                } else {
                    lo = sext32(a / b);
                    hi = sext32(a % b);
                }
            }
            printf("%016" PRIx64 " %016" PRIx64 "\n", hi, lo);
        }
    }
    return 0;
}
