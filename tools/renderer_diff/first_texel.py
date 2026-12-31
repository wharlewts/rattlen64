"""Reconstruct the first sample of the pinned forward R1 draws for diagnostics.

The captured dual-renderer buffer is the output oracle. These calculations
explain the source taps and visible coverage, without modeling hidden memory.
"""

from struct import unpack_from


def signed(value, bits):
    sign = 1 << (bits - 1)
    return ((value + sign) % (2 * sign)) - sign


def triangle(draw, x, y, copy, perspective):
    # All first writes precede YM. XH is the left edge. Slopes advance per quarter row.
    _, ym, yh = unpack_from('>HHH', draw, 2)
    if 4*y + 3 >= ym or 4*y + 3 < yh:
        raise ValueError('first write outside upper triangle')
    row = y - yh // 4

    def edge(offset):
        base, slope = unpack_from('>II', draw, offset)
        step = signed(slope, 30) // 4 & ~1
        return (signed(base, 28) & ~1) + row * 4 * step, step

    left, dl = edge(16)
    right, dr = edge(24)
    major = left + (3 * dl if dl < 0 else 0)
    samples = 0
    for sub in range(4):
        for lane in range(2):
            sample = (x << 16) + ((2*lane + sub % 2) << 14)
            if 4*y + sub >= yh and left + sub*dl <= sample < right + sub*dr:
                samples |= 1 << (sub*2 + lane)

    def coordinate(component):
        # STW coefficients have separate integer and fractional halfwords.
        start = 96 + component * 2
        v, dx, de, dy = (signed(unpack_from('>H', draw, start+i)[0], 16) * 65536
                        + unpack_from('>H', draw, start+i+16)[0] for i in (0, 8, 32, 40))
        value = (v + row * de) & ~511
        if dl < 0:
            value += 3 * ((de & ~511) - (dy & ~511)) // 4
        if not copy:
            value -= (major >> 8 & 255) * (dx >> 8 & ~1)
        value &= ~1023
        if not copy:
            value += (x - (major >> 16)) * (dx & ~31)
        return signed(value >> 16, 16)

    s, t, w = map(coordinate, range(3))
    if perspective:
        if w <= 0:
            raise ValueError('unexpected nonpositive W')
        s, t = (max(-32768, min(32767, (1 if v >= 0 else -1) * ((abs(v) << 15) // w)))
                for v in (s, t))
    return s, t, samples


def tile_coordinate(raw, mode, origin, limit, copy):
    shift = mode & 15
    v = signed(raw, 16) >> shift if shift <= 10 else signed(raw << (16-shift), 16)
    relative = v - (origin & 4095) * 8
    if not copy and (mode & 512 or not mode & 240):
        extent = ((limit >> 2) - (origin >> 2)) & 1023
        relative = max(0, min(relative, extent * 32))
    return relative


def masked(n, mode):
    bits = mode >> 4 & 15
    if bits == 0:
        return n & 4095
    period = 1 << min(10, bits)
    return (~n if mode & 256 and n & period else n) % period


def tap(tile, tex, x, y, weight):
    u, v = masked(x, tile), masked(y, tile >> 10)
    bits = 4 << (tile >> 51 & 3)
    row = ((tile >> 32 & 511) + v * (tile >> 41 & 511)) * 8
    address = ((row + u * bits // 8) ^ (v % 2 * 4)) % 4096
    if bits == 4:
        value = tex[address] >> (4 if u % 2 == 0 else 0) & 15
    else:
        value = int.from_bytes(tex[address:address+bits//8], 'big')
    return dict(u=u, v=v, tmem_byte=address, texel=value, weight_32=weight)


def trace(draw, state, tile_id, x, y, tex):
    modes = state[0x2f]
    tile, bounds = state[0x35, tile_id], state[0x32, tile_id]
    copy = modes >> 52 & 3 == 2
    fb4 = state[0x3f] >> 51 & 3 == 0
    if draw[0] & 63 == 0x24:
        s, t, ds, dt = unpack_from('>hhhh', draw, 8)
        start = int.from_bytes(draw[4:8], 'big')
        if not copy:
            s += ds * (x*4 - (start >> 12 & 4095)) // 128
            t += dt * (y - (start & 4095)//4) // 32
        stop = int.from_bytes(draw[:4], 'big')
        samples = 0
        for i in range(8):
            px = x * 4 + (i // 2) % 2 + (i % 2) * 2
            py = y * 4 + i // 2
            if (start >> 12 & 4095) <= px < (stop >> 12 & 4095) and (start & 4095) <= py < (stop & 4095):
                samples |= 1 << i
    else:
        s, t, samples = triangle(draw, x, y, copy, modes & (1 << 51))
    sx = tile_coordinate(s, tile, bounds >> 44, bounds >> 12, copy)
    ty = tile_coordinate(t, tile >> 10, bounds >> 32, bounds, copy)
    u, fx = divmod(sx, 32)
    v, fy = divmod(ty, 32)
    # The copy path bypasses coverage. FB4 writes zero without a texture fetch.
    taps = []
    if not fb4:
        if copy or not modes & (1 << 45):
            taps.append(tap(tile, tex, u, v, 32))
        else:
            a = max(0, fx + fy - 32)
            for i, weight in enumerate((32-fx-fy+a, fx-a, fy-a, a)):
                if weight:
                    taps.append(tap(tile, tex, u + i%2, v + i//2, weight))
    return dict(tile_word=f'{tile:016x}', tile_size=f'{bounds:016x}', st_5=[s, t],
                relative_st_5=[sx, ty], texel_bits=4 << (tile >> 51 & 3), taps=taps,
                coverage_mask=None if copy else samples)
