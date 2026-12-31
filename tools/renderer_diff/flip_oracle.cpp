// Standalone conformance probe for the pinned ParaLLEl-RDP build.
// Write only after both renderers agree on the complete logical memories.
#include "conformance_utils.hpp"
#include "global_managers.hpp"
#include "global_managers_init.hpp"
#include <fstream>
#include <initializer_list>
#include <string>

using namespace RDP;

static bool save(const std::string &name, const uint8_t *bytes, size_t length)
{
    std::vector<uint8_t> logical(length);
    for (size_t i = 0; i < length; ++i)
        logical[i] = bytes[i ^ 3];
    std::ofstream out(name, std::ios::binary);
    out.write(reinterpret_cast<const char *>(logical.data()), length);
    out.close();
    return bool(out);
}

static bool capture(ReplayerState &s, unsigned opcode)
{
    for (auto *driver : {s.reference.get(), s.gpu.get()})
    {
        clear_rdram(*driver);
        driver->invalidate_caches();
        if (driver->get_rdram_size() != 4194304)
            return false;
        memset(driver->get_rdram(), 0xee, 4194304);
        auto *tex = driver->get_tmem();
        memset(tex, 0, 4096);
        // Four RGBA5551 texels per line. Odd TMEM lines exchange word halves.
        for (unsigned y = 0; y < 4; y++)
            for (unsigned x = 0; x < 4; x++)
            {
                unsigned offset = (8 * y + 2 * x) ^ ((y & 1) * 4) ^ 3;
                unsigned color = (1 + x + 6 * y) * 0x842 + 1;
                tex[offset] = uint8_t(color >> 8);
                tex[offset ^ 1] = uint8_t(color);
            }
        driver->flush_caches();
    }
    std::vector<uint32_t> commands;
    auto issue = [&](std::initializer_list<uint32_t> words) {
        commands.insert(commands.end(), words.begin(), words.end());
        s.combined->command(Op(*words.begin() >> 24), unsigned(words.size()), words.begin());
    };
    issue({0x3f080007, 0x00100000});
    issue({0x3c887f10, 0x88fcf279});
    issue({0x2d000000, 0x00020020});
    issue({0x35100200, 0});
    issue({0x32000000, 0x0000c00c});
    issue({0x2f002cf0, 0});
    issue({opcode << 24 | 0x0001000c, 0, 0, 0x04000400});
    issue({0x29000000, 0});
    s.combined->signal_complete();
    auto &a = *s.reference;
    auto &b = *s.gpu;
    a.idle();
    b.idle();
    auto prefix = std::to_string(opcode);
    return !memcmp(a.get_rdram(), b.get_rdram(), 4194304) &&
           !memcmp(a.get_tmem(), b.get_tmem(), 4096) &&
           save(prefix + ".dpc", reinterpret_cast<const uint8_t *>(commands.data()), commands.size() * 4) &&
           save(prefix + ".rdram", a.get_rdram(), 4194304) &&
           save(prefix + ".tmem", a.get_tmem(), 4096);
}

static bool run()
{
    ReplayerState state;
    return state.init() && capture(state, 0x24) && capture(state, 0x25);
}

int main()
{
    Granite::Global::init();
    setup_filesystems();
    bool ok = run();
    Granite::Global::deinit();
    return ok ? 0 : 1;
}
