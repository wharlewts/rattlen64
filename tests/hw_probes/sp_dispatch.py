"""Freeze IP2 and issue predictions before relocating the guest's dispatch delay."""
from itertools import product
from pathlib import Path
from struct import pack
import json

from audit_pair import digest,require
from physical import boot
import spram_carry as carry

study,ref,old = carry.study,carry.ref,carry.old
ROOT = Path(__file__).parent
PLAN = ROOT/"sp-dispatch-plan.json"
KEYS = tuple(product(ref.PHASES,range(4),(False,True),(19,),(False,True)))
VARIANTS = ("original0","original1","original2","after1","after2")
POS = 0x1960+0x80000d54-0x80000400
STORES = bytes.fromhex("ac8901e4 ac8a01e8 ac8b01ec ac8d01f0 ac8e01f4 ac8f01f8 ac9801fc")
RETURN = bytes.fromhex("03e00008 34a51740")


def move(image,pad):
    require(pad in (1,2),"bad displacement")
    zeros = bytes(4*pad)
    original = zeros+STORES+RETURN
    require(image[POS:POS+len(original)]==original,"wrong reference")
    result = bytearray(image)
    result[POS:POS+len(original)] = STORES+zeros+RETURN
    result[16:24] = pack(">II",*boot.compute_cic6102_crc(result))
    require(image[24:POS]==result[24:POS] and image[POS+28+4*pad:]==result[POS+28+4*pad:],
            "resident changed")
    return bytes(result)


def images(root):
    inputs = ref.images(root,carry.PADDED,carry.matched)
    original = old.read(carry.PANEL)["variants"]
    for index,silent in product(range(24),(False,True)):
        pad = index//8
        image = inputs[index,silent]
        require(digest(image)==original[pad]["images"][2*(index%8)+silent],"wrong source")
        if pad:
            carry.padding(inputs[index%8,silent][0x1960:],image[0x1960:],pad)
    return {v:{(i,s):move(b,int(v[-1])) if v.startswith("after") else b
               for (i,s),b in inputs.items() if i//8==int(v[-1])} for v in VARIANTS}


def hashes(arms):
    return {v:[digest(arm[k]) for k in sorted(arm)] for v,arm in arms.items()}


def forecast(panel,issue):
    bits = []
    for (gap,action),residue in zip(ref.schedule(panel),issue,strict=True):
        accept = 6+(-(int(residue)+6))%9
        new = (gap+1)*6 >= accept+(63 if action<2 else 108)
        bits.append(str((action&1)^int(not new)))
    return "".join(bits)


def template():
    doc = old.read(carry.PANEL)
    table = {}
    for pad,panel in enumerate(doc["variants"]):
        for key,r in zip(carry.KEYS,panel["runs"],strict=True):
            p,s,_,_,status = key
            if not status:
                obs = old.restore(r,key)
                entry = dict(issue=r["issue"],bits=forecast(s,r["issue"]))
                require(entry["bits"]==bits(obs),"wrong deadline prediction")
                label = f"{pad}-{p}-{s}"
                require(table.setdefault(label,entry)==entry,"ambiguous displacement")
    return table


def bits(obs):
    return "".join(str(w>>10&1) for w in obs["observations"])


def predict(raw,schedule,variant,table):
    pair = ref.deltas(raw[::2],32),ref.deltas(raw[1::2],24)
    origins = study.maps(study.STAGES)[1].get(pair,set())
    require(len(origins)==1,"unknown origin")
    p, = origins
    return p,table[f"{variant[-1]}-{p}-{schedule}"]


def freeze(root):
    with ref.registered(carry.PADDED,carry.Checker,carry.COMMAND):
        return dict(parent=digest(carry.PANEL.read_bytes()),ordinal=19,variants=list(VARIANTS),
                    runners=study.templates()[0],images=hashes(images(root)),table=template())


if __name__=="__main__":
    import sys
    print(json.dumps(freeze(Path(sys.argv[1])),separators=(",",":")))
