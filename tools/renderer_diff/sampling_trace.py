"""Reduce differences in the frozen one-cycle panel to single pixels.

These traces explain actual replay results. The independent dual-renderer
capture remains the only oracle for scoring. No hidden coverage is inferred.
"""

from struct import unpack_from

from draws import digest
from first_texel import signed, tap, tile_coordinate
import seeded


def triangle(draw, x, y):
    """Recover STW and the geometric mask of a shaded, textured Z triangle."""
    _, yl, ym, yh = unpack_from('>HHHH', draw)
    row = y - yh // 4
    forward = bool(draw[1] & 128)

    def edge(offset, subrow):
        base, slope = unpack_from('>II', draw, offset)
        return (signed(base, 28) & ~1) + subrow * (signed(slope, 30) // 4 & ~1)

    mask = 0
    for sub in range(4):
        py = 4*y + sub
        major = edge(16, row*4 + sub)
        minor = edge(8, py - ym) if py >= ym else edge(24, row*4 + sub)
        lo, hi = (major, minor) if forward else (minor, major)
        for lane in range(2):
            px = (x*4 + lane*2 + sub%2) << 14
            if yh <= py < yl and lo <= px < hi:
                mask |= 1 << (2*sub + lane)

    late = forward == (edge(16, 1) < edge(16, 0))
    anchor = edge(16, row*4 + (3 if late else 0))

    def coordinate(component):
        pos = 96 + component * 2
        v, dx, de, dy = (unpack_from('>h', draw, pos+i)[0] * 65536
                         + unpack_from('>H', draw, pos+i+16)[0] for i in (0, 8, 32, 40))
        start = (v + row*de) & ~511
        if late:
            start += 3*((de & ~511) - (dy & ~511)) // 4
        start -= ((anchor >> 8) & 255) * (dx >> 8 & ~1)
        value = (start & ~1023) + (x - (anchor >> 16)) * (dx & ~31)
        return signed(value >> 16, 16)

    return list(map(coordinate, range(3))), mask


def project(v, w, old):
    if w <= 0:
        return 32767
    if old:
        q = (1 if v >= 0 else -1) * ((abs(v) << 15) // w)
    else:
        d, f = divmod(w << (15 - w.bit_length()), 256)

        def point(n):
            return 14979 if n == 70 else (1048576 + n//2) // n

        inv = point(d) + (point(d+1) - point(d))*f // 256
        q = (2 * v * inv) >> (w.bit_length() - 1)
    return min(32767, max(-32768, q))


def relative(raw, mode, lo, hi, old):
    if old:
        return tile_coordinate(raw, mode, lo, hi, False)
    v = tile_coordinate(raw, mode, 0, 0, True)
    if mode & 512 or not mode & 240:
        if v >= (hi & 4095) * 8:
            return (((hi >> 2) - (lo >> 2)) & 1023) * 32
        return max(0, v - (lo & 4095)*8)
    return v - (lo & 4095)*8


def trace(state, tex, stw, mask, old):
    tile, bounds, modes = state
    s, t = stw[:2]
    if modes & (1 << 51):
        s, t = (project(v, stw[2], old) for v in (s, t))
    sx = relative(s, tile, bounds >> 44, bounds >> 12, old)
    ty = relative(t, tile >> 10, bounds >> 32, bounds, old)
    u, fx = divmod(sx, 32)
    v, fy = divmod(ty, 32)
    if modes & (1 << 45):
        extra = max(0, fx + fy - 32)
        weights = (32-fx-fy+extra, fx-extra, fy-extra, extra)
    else:
        weights = (32,)
    taps = []
    for i, weight in enumerate(weights):
        if weight:
            source = tap(tile, tex, u+i%2, v+i//2, weight)
            if not old and source['v'] > 255:
                # In this panel all high rows come from point conversion.
                if len(weights) != 1 or not (tile >> 14 & 15):
                    raise ValueError('unsupported high-row diagnostic')
                source = tap(tile & ~(1023 << 10), tex, u+i%2, source['v'] % 256, weight)
            taps.append(source)
    return dict(st_5=[s, t], relative_st_5=[sx, ty], coverage_mask=mask, taps=taps)


def probe(runner, commands, ram, tex, start, pixel, sample, bits):
    """Check the clipped pixel, all untouched bytes and actual tap sensitivity."""
    end = start + len(pixel)
    if seeded.run(runner, commands, ram, tex) != ram[:start] + pixel + ram[end:]:
        raise ValueError('one-pixel reduction changed output')
    changed = bytearray(tex)
    for point in sample['taps']:
        addr = point['tmem_byte']
        if bits == 4:
            changed[addr] ^= 15 if point['u'] % 2 else 240
        else:
            changed[addr] ^= 255
            changed[addr+1] ^= 255
    result = seeded.run(runner, commands, ram, changed)
    altered = result[start:end]
    if pixel == altered or result != ram[:start] + altered + ram[end:]:
        raise ValueError('predicted texel perturbation failed')
    return dict(**sample, pixel=pixel.hex(), altered_pixel=altered.hex(),
                altered_tmem_sha256=digest(changed), altered_rdram_sha256=digest(result))


def rectangle_mask(rect, scissor, x, y):
    """Quarter-pixel coordinates are half-open on both axes."""
    left = max(rect >> 12 & 4095, scissor >> 44 & 4095)
    top = max(rect & 4095, scissor >> 32 & 4095)
    right = min(rect >> 44 & 4095, scissor >> 12 & 4095)
    bottom = min(rect >> 32 & 4095, scissor & 4095)
    mask = 0
    for i in range(8):
        px, py = x*4 + (i//2)%2 + 2*(i%2), y*4 + i//2
        if left <= px < right and top <= py < bottom:
            mask |= 1 << i
    return mask


def reduce_pixel(runners, commands, ram, tex, images, first):
    """Keep the original fractional right and bottom scissor limits."""
    image = int.from_bytes(commands[:8], 'big')
    stride = 1 << ((image >> 51 & 3) - 1)
    start = first - first % stride
    y, x = divmod((start - (image & 0x3ffffff)) // stride, (image >> 32 & 1023) + 1)
    offset = len(commands) - (24 if stride == 1 else 184)
    draw = commands[offset:]
    if not commands.endswith(seeded.SYNC) or draw[0] != (0x25 if stride == 1 else 0x0f):
        raise ValueError('unexpected one-cycle primitive')
    tile_id = (draw[4] if stride == 1 else draw[1]) & 7
    state = {}
    for pos in range(0, offset, 8):
        word = int.from_bytes(commands[pos:pos+8], 'big')
        op = word >> 56
        if op not in (0x35, 0x32) or word >> 24 & 7 == tile_id:
            state[op] = word
    tile, bounds, modes = state[0x35], state[0x32], state[0x2f]
    if modes >> 52 & 3:
        raise ValueError('unexpected cycle')
    if stride == 1:
        s, t, ds, dt = unpack_from('>hhhh', draw, 8)
        origin = int.from_bytes(draw[4:8], 'big')
        stw = [s + ds*(y - (origin & 4095)//4)//32, t + dt*(x*4 - (origin >> 12 & 4095))//128]
        mask = rectangle_mask(int.from_bytes(draw[:8], "big"), state[0x2d], x, y)
    else:
        stw, mask = triangle(draw, x, y)
    right = min(4*x+4, state[0x2d] >> 12 & 4095)
    bottom = min(4*y+4, state[0x2d] & 4095)
    clip = (0x2d << 56 | x << 46 | y << 34 | right << 12 | bottom).to_bytes(8, 'big')
    samples = sum(1 << i for i in range(8)
                  if 4*x + (i//2)%2 + 2*(i%2) < right and 4*y + i//2 < bottom)
    reduced = commands[:offset] + clip + draw
    result = dict(x=x, y=y, stw=stw, tile=f'{tile:016x}', bounds=f'{bounds:016x}', clip=clip.hex())
    for label, runner, data in zip(('baseline', 'candidate'), runners, images):
        pixel = data[start:start+stride]
        coverage = mask if label == 'baseline' else mask & samples
        if stride == 2 and (pixel[1] & 1) != (coverage.bit_count() >= 5):
            raise ValueError('visible coverage disagrees')
        sample = trace((tile, bounds, modes), tex, stw, coverage, label == 'baseline')
        result[label] = probe(runner, reduced, ram, tex, start, pixel, sample, 4 << (tile >> 51 & 3))
    return result
