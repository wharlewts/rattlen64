// Optional, external conformance adapter. Never linked into the console.
// Target API: https://github.com/Themaister/parallel-rdp/tree/1cecd042b2619bc505c12bfdc713808386f2b54d
#include "conformance_utils.hpp"
#include "global_managers.hpp"
#include "global_managers_init.hpp"
#include <cstdio>
#include <fstream>
#include <initializer_list>
#include <string>

using namespace RDP;

static void issue(ReplayerDriver &target, std::initializer_list<uint32_t> words)
{
    target.command(Op(*words.begin() >> 24), unsigned(words.size()), words.begin());
}

static void triangle(ReplayerState &s, unsigned mid, unsigned bottom, unsigned clip, uint32_t blend,
                     unsigned top = 1, uint32_t xm = 0xfffe1829, uint32_t xh = 0xe092b,
                     bool draw110 = false, unsigned aa = 0)
{
    // Four edge words measured on triangles-rgba draw 119. Relocate color image.
    // https://hcs64.com/files/RDP_COMMANDS.pdf#page=13
    constexpr uint32_t address = 0x100000;
    clear_rdram(*s.reference);
    clear_rdram(*s.gpu);
    auto &target = *s.combined;
    issue(target, {0x3f180007, address});
    issue(target, {0x2d000000, (32u << 12) | clip});
    issue(target, {0x2f000000, 0x804c0200u | (aa << 3)});
    issue(target, {0x3c000000, 0});
    issue(target, {0x39000000, blend});
    issue(target, {(draw110 ? 0x08800000u : 0x08000000u) | bottom, mid << 16 | top,
                   draw110 ? 0xae8aeu : 0xb1364u, 0,
                   xh, 0, xm, 0});
    target.signal_complete();
    for (auto *driver : {s.reference.get(), s.gpu.get()})
    {
        driver->idle();
        auto *pixels = reinterpret_cast<const uint32_t *>(driver->get_rdram() + address);
        printf("TRI %u %u %u %08x %u %08x %08x %u %s", mid, bottom, clip, blend, top, xm, xh, aa,
               driver == s.reference.get() ? "angry" : "parallel");
        for (unsigned i = 0; i < 64; i++)
            printf(" %08x", pixels[i]);
        puts("");
    }
}

static bool scanout(ReplayerState &s, const std::string &path, unsigned scale, unsigned mode)
{
    std::ifstream source(path, std::ios::binary);
    std::vector<uint8_t> frame(320 * 237 * 4);
    if (!source.read(reinterpret_cast<char *>(frame.data()), frame.size()) ||
        source.peek() != std::char_traits<char>::eof())
        return false;
    for (auto *driver : {s.reference.get(), s.gpu.get()})
    {
        clear_rdram(*driver);
        driver->invalidate_caches();
        auto *memory = driver->get_rdram() + 0x100000;
        for (size_t i = 0; i < frame.size(); i++)
            memory[i ^ 3] = frame[i];
        driver->flush_caches();
    }
    auto &v = *s.combined;
    v.set_vi_register(VIRegister::Origin, 0x100000);
    v.set_vi_register(VIRegister::Width, 320);
    v.set_vi_register(VIRegister::Control, mode);
    v.set_vi_register(VIRegister::VSync, 525);
    v.set_vi_register(VIRegister::XScale, 512);
    v.set_vi_register(VIRegister::YScale, scale);
    v.set_vi_register(VIRegister::VStart, 0x2501ff);
    v.set_vi_register(VIRegister::HStart, 640 << 16);
    v.end_frame();
    v.set_vi_register(VIRegister::HStart, 0x6c02ec);
    for (unsigned field = 0; field < 2; field++)
    {
        v.set_vi_register(VIRegister::VCurrentLine, field);
        v.end_frame();
        for (unsigned k = 0; k < 2; k++)
        {
            const auto &data = s.iface.scanout_result[k];
            std::string name = path + "." + std::to_string(mode) + "." + std::to_string(scale)
                             + "." + std::to_string(field) + (k ? ".parallel" : ".angry");
            printf("VI %s %u %u\n", name.c_str(), s.iface.widths[k], s.iface.heights[k]);
            if (s.iface.widths[k] != 640 || s.iface.heights[k] != 240 || data.size() != 640 * 240)
                return false;
            std::ofstream output(name, std::ios::binary);
            if (!output.write(reinterpret_cast<const char *>(data.data()), data.size() * 4))
                return false;
        }
    }
    return true;
}

static int run(int argc, char **argv)
{
    ReplayerState s;
    if (!s.init())
        return 1;
    triangle(s, 42, 21, 32, 0xff00);
    triangle(s, 21, 42, 32, 0xff00);
    triangle(s, 42, 43, 32, 0xff00);
    triangle(s, 42, 21, 0, 0xff00);
    for (uint32_t color : {0xffff0000u, 0x00ff0000u, 0xffu})
        triangle(s, 42, 43, 32, color);
    for (unsigned q = 0; q < 4; q++)
    {
        triangle(s, 42, 43, 32, 0xff00, q);
        triangle(s, 42, 28 + q, 32, 0xff00, 0);
        triangle(s, 42, 43, 32, 0xff00, 0, q << 14);
        triangle(s, 42, 43, 32, 0xff00, 0, 0xfffe1829, (28 + q) << 14);
    }
    for (unsigned major : {0x7069fu, 0x70000u, 0x74000u, 0x78000u, 0x7c000u, 0x80000u})
        for (unsigned aa : {0u, 1u})
            triangle(s, 6, 14, 32, 0xff00, 3, 0x6938c, major, true, aa);
    for (int i = 1; i < argc; i++)
        for (unsigned scale : {1024u, 512u})
            for (unsigned mode : {3u, 515u})
                if (!scanout(s, argv[i], scale, mode))
                    return 2;
    return 0;
}

int main(int argc, char **argv)
{
    Granite::Global::init();
    setup_filesystems();
    int result = run(argc, argv);
    Granite::Global::deinit();
    return result;
}
