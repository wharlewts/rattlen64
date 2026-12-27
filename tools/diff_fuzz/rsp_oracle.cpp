// Independent parallel-rsp C++ differential oracle for rattlen64 Track 1 (RSP VU).
// Compiles directly against a local parallel-rsp checkout (vfunctions.cpp, reciprocal.cpp, rsp_core.cpp).

#include "rsp_op.hpp"
#include "state.hpp"
#include <cstdint>
#include <cstdio>
#include <cstring>

using namespace RSP;

using VUOp = void (*)(RSP::CPUState *, unsigned vd, unsigned vs, unsigned vt, unsigned e);

static VUOp lookup_op(unsigned funct) {
    switch (funct & 63u) {
        case 0x00: return RSP_VMULF;
        case 0x01: return RSP_VMULU;
        case 0x02: return RSP_VRNDP;
        case 0x03: return RSP_VMULQ;
        case 0x04: return RSP_VMUDL;
        case 0x05: return RSP_VMUDM;
        case 0x06: return RSP_VMUDN;
        case 0x07: return RSP_VMUDH;
        case 0x08: return RSP_VMACF;
        case 0x09: return RSP_VMACU;
        case 0x0A: return RSP_VRNDN;
        case 0x0B: return RSP_VMACQ;
        case 0x0C: return RSP_VMADL;
        case 0x0D: return RSP_VMADM;
        case 0x0E: return RSP_VMADN;
        case 0x0F: return RSP_VMADH;
        case 0x10: return RSP_VADD;
        case 0x11: return RSP_VSUB;
        case 0x13: return RSP_VABS;
        case 0x14: return RSP_VADDC;
        case 0x15: return RSP_VSUBC;
        case 0x1D: return RSP_VSAR;
        case 0x20: return RSP_VLT;
        case 0x21: return RSP_VEQ;
        case 0x22: return RSP_VNE;
        case 0x23: return RSP_VGE;
        case 0x24: return RSP_VCL;
        case 0x25: return RSP_VCH;
        case 0x26: return RSP_VCR;
        case 0x27: return RSP_VMRG;
        case 0x28: return RSP_VAND;
        case 0x29: return RSP_VNAND;
        case 0x2A: return RSP_VOR;
        case 0x2B: return RSP_VNOR;
        case 0x2C: return RSP_VXOR;
        case 0x2D: return RSP_VNXOR;
        case 0x30: return RSP_VRCP;
        case 0x31: return RSP_VRCPL;
        case 0x32: return RSP_VRCPH;
        case 0x33: return RSP_VMOV;
        case 0x34: return RSP_VRSQ;
        case 0x35: return RSP_VRSQL;
        case 0x36: return RSP_VRSQH;
        case 0x37:
        case 0x3F: return RSP_VNOP; // VNULL also maps to VNOP in parallel-rsp/rsp_jit.cpp
        default:   return RSP_RESERVED;
    }
}

int main() {
    CPUState state;
    unsigned funct, e, vd_reg, vs_reg, vt_reg;
    unsigned vs_in[8], vt_in[8], vd_in[8];
    unsigned ahi[8], amd[8], alo[8];
    unsigned vco, vcc, vce, div_in, div_out, dp_flag;

    while (scanf("%x %x %x %x %x", &funct, &e, &vd_reg, &vs_reg, &vt_reg) == 5) {
        for (int i = 0; i < 8; i++) if (scanf("%x", &vs_in[i]) != 1) return 1;
        for (int i = 0; i < 8; i++) if (scanf("%x", &vt_in[i]) != 1) return 1;
        for (int i = 0; i < 8; i++) if (scanf("%x", &vd_in[i]) != 1) return 1;
        for (int i = 0; i < 8; i++) if (scanf("%x", &ahi[i]) != 1) return 1;
        for (int i = 0; i < 8; i++) if (scanf("%x", &amd[i]) != 1) return 1;
        for (int i = 0; i < 8; i++) if (scanf("%x", &alo[i]) != 1) return 1;
        if (scanf("%x %x %x %x %x %x", &vco, &vcc, &vce, &div_in, &div_out, &dp_flag) != 6) return 1;

        std::memset(&state.cp2, 0, sizeof(state.cp2));

        vd_reg &= 31u;
        vs_reg &= 31u;
        vt_reg &= 31u;
        e &= 15u;

        // Deterministic initialization order (matches rattle_rsp_fuzz.rt exactly)
        for (int i = 0; i < 8; i++) state.cp2.regs[vd_reg].e[i] = static_cast<uint16_t>(vd_in[i]);
        for (int i = 0; i < 8; i++) state.cp2.regs[vt_reg].e[i] = static_cast<uint16_t>(vt_in[i]);
        // VZERO reads vs even with an aliased destination. The divider
        // encodes an element in the same field and keeps its old vd lanes.
        bool vector_source = (funct < 0x30 || (funct >= 0x38 && funct < 0x3F))
            && funct != 0x1D && funct != 0x02 && funct != 0x0A;
        if (vector_source || (vs_reg != vd_reg && vs_reg != vt_reg)) {
            for (int i = 0; i < 8; i++) state.cp2.regs[vs_reg].e[i] = static_cast<uint16_t>(vs_in[i]);
        }

        for (int i = 0; i < 8; i++) {
            state.cp2.acc.e[RSP_ACC_HI + i] = static_cast<uint16_t>(ahi[i]);
            state.cp2.acc.e[RSP_ACC_MD + i] = static_cast<uint16_t>(amd[i]);
            state.cp2.acc.e[RSP_ACC_LO + i] = static_cast<uint16_t>(alo[i]);
        }

        rsp_set_flags(state.cp2.flags[RSP_VCO].e, static_cast<uint16_t>(vco & 0xFFFFu));
        rsp_set_flags(state.cp2.flags[RSP_VCC].e, static_cast<uint16_t>(vcc & 0xFFFFu));
        rsp_set_flags(state.cp2.flags[RSP_VCE].e, static_cast<uint16_t>(vce & 0x00FFu));

        state.cp2.div_in  = static_cast<int16_t>(static_cast<uint16_t>(div_in));
        state.cp2.div_out = static_cast<int16_t>(static_cast<uint16_t>(div_out));
        state.cp2.dp_flag = static_cast<int8_t>(dp_flag ? 1 : 0);

        VUOp fn = lookup_op(funct);
        fn(&state, vd_reg, vs_reg, vt_reg, e);

        uint16_t out_vco = static_cast<uint16_t>(rsp_get_flags(state.cp2.flags[RSP_VCO].e));
        uint16_t out_vcc = static_cast<uint16_t>(rsp_get_flags(state.cp2.flags[RSP_VCC].e));
        uint16_t out_vce = static_cast<uint16_t>(rsp_get_flags(state.cp2.flags[RSP_VCE].e)) & 0x00FFu;
        uint16_t out_div_in  = static_cast<uint16_t>(state.cp2.div_in);
        uint16_t out_div_out = static_cast<uint16_t>(state.cp2.div_out);
        unsigned out_dp      = state.cp2.dp_flag ? 1u : 0u;

        // Output: vd[0..7] ahi[0..7] amd[0..7] alo[0..7] vco vcc vce div_in div_out dp_flag
        for (int i = 0; i < 8; i++) printf("%04x ", state.cp2.regs[vd_reg].e[i]);
        for (int i = 0; i < 8; i++) printf("%04x ", state.cp2.acc.e[RSP_ACC_HI + i]);
        for (int i = 0; i < 8; i++) printf("%04x ", state.cp2.acc.e[RSP_ACC_MD + i]);
        for (int i = 0; i < 8; i++) printf("%04x ", state.cp2.acc.e[RSP_ACC_LO + i]);
        printf("%04x %04x %02x %04x %04x %u\n", out_vco, out_vcc, out_vce, out_div_in, out_div_out, out_dp);
    }
    return 0;
}
