// Included in a scratch copy of the pinned upstream conformance generator.
#include <cstdlib>
#include <fstream>
#include <stdexcept>

namespace RDP
{
static void write_capture(const std::string &suffix, const uint8_t *a, const uint8_t *b,
                          size_t size, unsigned swap)
{
    if (!size || !a || !b || memcmp(a, b, size))
        throw std::runtime_error("dual renderer disagreement in " + suffix);
    std::vector<char> data(size);
    for (size_t i = 0; i < size; ++i)
        data[i] = char(a[i ^ swap]);
    std::ofstream out(std::string(std::getenv("RN_RDP_CAPTURE")) + suffix, std::ios::binary);
    out.write(data.data(), size);
    out.close();
    if (!out)
        throw std::runtime_error("failed to write " + suffix);
}

static void snapshot(ReplayerState &s, bool initial, const std::string &id = "")
{
    auto &a = *s.reference;
    auto &b = *s.gpu;
    auto ram = s.builder.get_rdram_size();
    auto hidden = s.builder.get_hidden_rdram_size();
    if (a.get_rdram_size() != ram || b.get_rdram_size() != ram ||
        a.get_hidden_rdram_size() < hidden || b.get_hidden_rdram_size() != hidden ||
        hidden * 2 != ram)
        throw std::runtime_error("unexpected renderer memory sizes");
    const auto tag = id + (initial ? ".init_" : ".");
    write_capture(tag + "rdram", a.get_rdram(), b.get_rdram(), ram, 3);
    write_capture(tag + "hidden", a.get_hidden_rdram(), b.get_hidden_rdram(), hidden, 0);
    // Retain raw TMEM for compatibility with upstream-sampling.json.
    write_capture(tag + "tmem", a.get_tmem(), b.get_tmem(), 4096, 0);
    if (!initial)
    {
        if (capture_words[0].size() != capture_words[1].size())
            throw std::runtime_error("different command counts");
        write_capture(id + ".dpc", reinterpret_cast<const uint8_t *>(capture_words[0].data()),
                      reinterpret_cast<const uint8_t *>(capture_words[1].data()),
                      capture_words[0].size() * 4, 3);
    }
}
}
