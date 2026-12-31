// Included only by the private copy of vi_conformance.cpp.
#include <fstream>
#include <stdexcept>

namespace RDP
{
static std::ofstream trace;

struct VIRecorder
{
    ReplayerDriver &driver;

    void set_vi_register(VIRegister reg, uint32_t value)
    {
        trace << "reg " << unsigned(reg) << ' ' << value << '\n';
        driver.set_vi_register(reg, value);
    }

    void set_vi_register_for_scanline(unsigned line, uint32_t h, uint32_t x)
    {
        trace << "line " << line << ' ' << h << ' ' << x << '\n';
        driver.set_vi_register_for_scanline(line, h, x);
    }

    void set_crop_rect(unsigned left, unsigned right, unsigned top, unsigned bottom)
    {
        trace << "crop " << left << ' ' << right << ' ' << top << ' ' << bottom << '\n';
        driver.set_crop_rect(left, right, top, bottom);
    }
};

static void store_vi(const std::string &name, const void *data, size_t size)
{
    std::ofstream out(name, std::ios::binary);
    if (size)
        out.write(static_cast<const char *>(data), size);
    out.close();
    if (!out)
        throw std::runtime_error("VI write failed " + name);
}

static void vi_input(const std::string &name, ReplayerDriver &driver)
{
    store_vi(name + ".ram", driver.get_rdram(), driver.get_rdram_size());
    store_vi(name + ".hidden", driver.get_hidden_rdram(), driver.get_hidden_rdram_size());
}

static void vi_image(const std::string &name, const std::vector<Interface::RGBA> &pixels,
                     unsigned width, unsigned height)
{
    static_assert(sizeof(Interface::RGBA) == 4, "RGBA packing");
    trace << "image " << name << ' ' << width << ' ' << height << std::endl;
    if (!trace || pixels.size() != size_t(width) * height)
        throw std::runtime_error("invalid VI image");
    store_vi(name + ".rgba", pixels.data(), pixels.size() * 4);
}

static void vi_frame(ReplayerState &s, unsigned i)
{
    trace << "field " << i << '\n';
    auto a = std::to_string(i) + ".angrylion";
    auto b = std::to_string(i) + ".parallel";
    vi_input(a, *s.reference);
    vi_input(b, *s.gpu);
    unsigned counts[] = {s.iface.frame_count_for_context[0], s.iface.frame_count_for_context[1]};
    s.combined->end_frame();
    for (unsigned index = 0; index < 2; index++)
    {
        if (s.iface.frame_count_for_context[index] != counts[index] + 1)
            throw std::runtime_error("missing or extra VI field");
        vi_image(index ? b : a, s.iface.scanout_result[index], s.iface.widths[index], s.iface.heights[index]);
    }
}
}
