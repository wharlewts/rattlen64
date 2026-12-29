"""Derive six separate register-8 obligations and inject one low-bit flip per wrapper."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import shutil

import immediate
from imm6_build import imm6_tree
from prove_repeat_lw import tree_digest


HERE = Path(__file__).resolve().parent
OPS = dict(ori=13,andi=12,xori=14,lui=15,addiu=9,daddiu=25)
TARGET = "    n.step();"
FAULT = "    n.cpu.gpr[8] = n.cpu.gpr[8] ^ 1;\n"


def project(specs,name,opcode):
    start = "abbrev pub step_imm6_fetch_uncached :"
    clause = start+specs.split(start)[1].split("\n\n")[0]
    head = clause.split(" → (word / 67108864 ≢ 9")[0]
    if not head.endswith("word ≡ word_at pre.bus.rdram pp"):
        raise ValueError("fetch premise")
    line = next(x for x in clause.splitlines() if f"≡ {opcode} → get_elem?" in x)
    result = line.split("≡ Some ")[1]
    result = result[:-2] if result.endswith(")))") and opcode==25 else result[:-1]
    if result.count("(")!=result.count(")"):
        raise ValueError(result)
    return head.replace("step_imm6_fetch_uncached",name)+f""" →
    word / 67108864 ≡ {opcode} → rt_field word ≡ 8 →
    gpr_is pre.cpu.gpr (base_field word) base →
    get_elem? post.cpu.gpr 8 ≡ Some {result}
"""


def install(tree,fault):
    lib = tree/"n64/src/lib.rt"
    spec = tree/"n64/specs/Lib.antt"
    proof = tree/"n64/proofs/Lib.antt"
    source,definitions,lemmas = [f.read_text() for f in (lib,spec,proof)]
    imports = ""
    for name,opcode in OPS.items():
        predicate = "result_"+name
        wrapper = "check_"+name
        definitions += "\n"+project(definitions,predicate,opcode)
        imports += "ghost { from Rattle.rattlen64_n64.specs use "+predicate+" };\n"
        source += f"\npub fn {wrapper}(n: &mut N64)\n    ensures {{ {predicate} n.old n.new }}\n{{\n    n.step();\n"
        if fault:
            source += FAULT
        source += "}\n"
        lemmas += f"""
pub {wrapper}-returns {{𝓁}} : needs.{wrapper}-returns-goal {{𝓁}}
{wrapper}-returns known =
    λ word base untimed halted kernel masked in_kseg1 aligned in_ram fetched opcode target based.
    let got = known.step.ensures.unnamed-23 word base untimed halted kernel masked in_kseg1 aligned in_ram fetched
        (grind only (opcode)) (grind only (opcode)) based in
    grind (default_tactic, opcode, target, got)
"""
    lib.write_text(source.replace("#![total]\n","#![total]\n"+imports))
    spec.write_text(definitions)
    proof.write_text(lemmas)


def dispatch():
    source = (HERE/"immediate.rt").read_text()
    if source.count(TARGET)!=1:
        raise ValueError("guest changed")
    arms = "".join(f"            {op} => rattlen64_n64::check_{name}(&mut n),\n" for name,op in OPS.items())
    block = "    if rt == 8 {\n        match op {\n"+arms+"            _ => n.step(),\n        }\n    } else { n.step(); }"
    return source.replace(TARGET,block)


def expected(fault):
    for line in immediate.rows("baseline"):
        fields = line.split()
        if fault and (int(fields[0])>>16)&31==8:
            fields[3] = str(int(fields[3])^1)
        yield " ".join(fields)


def generate(work,fault):
    tree = imm6_tree(work)
    install(tree,fault)
    tool = work/"tools/lw_sw_witness"
    (tool/"src").mkdir(parents=True)
    (tool/"proofs").mkdir()
    for name in ("Rattle.json","proofs/Lib.antt"):
        shutil.copy(HERE/name,tool/name)
    (tool/"src/main.rt").write_text(dispatch())
    return tree


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    args = parser.parse_args()
    result = {}
    for label in ("baseline","fault"):
        fault = label=="fault"
        tree = generate(args.work/label,fault)
        output = ("\n".join(expected(fault))+"\n").encode()
        result[label] = dict(tree=tree_digest(tree),output=sha256(output).hexdigest(),
                             witness=sha256(dispatch().encode()).hexdigest())
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
