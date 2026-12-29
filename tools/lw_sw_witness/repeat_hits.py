"""Validate non-evicting MI Repeat controls, including the second guest readback."""
from argparse import ArgumentParser
from itertools import product
import json


ROWS = list(product(range(6), range(3), (0x19F,0x11F), (False,True), (False,True)))
FIELDS = 'pre regs pc code data counters memory mode readback stable'.split()


MEM = "n64/src/mem.rt"
PREP = """    if (n64.bus.mi.mode & 0x80) != 0 {
        dcache_ensure_line_vi_mi("""
LOAD = "        dcache_read_u32_vi(&mut n64.cache, &mut n64.bus.rdram, vaddr, phys)"
STORE = "        dcache_write_u32_vi(&mut n64.cache, &mut n64.bus.rdram, vaddr, phys, val);"
LW = """            let v = vi_read_u32(n64, vaddr, p, cached);
            n64.cpu.write_gpr(rt, sign_ext32(v));"""
LW_HEADER = """        0x23 => {
            let p = if re { phys ^ 4 } else { phys };
"""
INDEX = "        let idx = ((vaddr >> 4) & 511) as usize;\n"
LOOK = INDEX+"        let victim = n64.cache.dcache[idx];\n"
MATCH = "victim.tag == phys >> 12"
MISS = "data counters stable"


def prepare_edit(test, action):
    insert = LOOK+"        if "+test+" { "+action+" }\n"
    return PREP.replace("        dcache_",insert+"        dcache_")


def affected(predicate, diagnostic):
    return [diagnostic if predicate(k,m,s,z) else "" for k,_,m,s,z in ROWS]


def lost_fill(paths):
    return [("regs readback "+MISS if not sw and not zero else MISS)
            if k in paths and mode == 0x19F else "" for k,_,mode,sw,zero in ROWS]


FAULTS = {
    "consume-hit": (MEM,PREP,prepare_edit("victim.valid && "+MATCH,"n64.bus.mi.mode &= !0x80u32;"),
                    affected(lambda k,m,s,z: k < 2 and m == 0x19F,"mode readback")),
    "lose-dirty": (MEM,LOAD,INDEX+"        n64.cache.dcache[idx].dirty = false;\n"+LOAD,
                   affected(lambda k,m,s,z: k == 1 and not s,"data stable")),
    "drop-mask": (MEM,STORE,INDEX+"        n64.cache.dcache[idx].written_mask = 0;\n"+STORE,
                  affected(lambda k,m,s,z: k == 1 and s,"data stable")),
    "skip-clean": (MEM,PREP,prepare_edit("victim.valid && !victim.dirty",
                                        "n64.cache.dcache[idx].tag = phys >> 12;"),lost_fill([2])),
    "accept-invalid": (MEM,PREP,prepare_edit("!victim.valid && "+MATCH,
                                             "n64.cache.dcache[idx].valid = true;"),lost_fill([3,4])),
    "skip-zero": (MEM,LW_HEADER+LW,LW_HEADER+"            if rt != 0 {\n"+LW+"\n            }",
                  affected(lambda k,m,s,z: k >= 2 and not s and z,MISS)),
}


def validate(result, expected):
    if result.returncode:
        raise RuntimeError(result.stderr[-4000:])
    rows = result.stdout.splitlines()
    errors = expected or [""]*len(ROWS)
    for (k, fetch, mode, store, zero), got, bad in zip(ROWS, rows, errors, strict=True):
        prefix = f'hits {k} {fetch} {str(store).lower()} {str(zero).lower()} {mode}'
        want = prefix + ''.join(f' {field} {"false" if field in bad.split() else "true"}' for field in FIELDS)
        if got != want:
            raise ValueError(f'got {got!r}, expected {want!r}')
    return rows


if __name__ == '__main__':
    from run_clean_miss import campaign
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--faults",action="store_true")
    args = parser.parse_args()
    print(json.dumps(campaign('repeat_hits.rt', FAULTS if args.faults else {}, validate), indent=2))
