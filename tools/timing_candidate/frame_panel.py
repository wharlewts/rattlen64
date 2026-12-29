"""Generate the directed edit panel for a separately patched tree."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proof_mutation"))
import mutate


def plan(root):
    rows = []
    def edit(file, function, before, after):
        path = Path("n64/src") / (file + ".rt")
        lines = (root / path).read_text().splitlines(keepends=True)
        start, = [i for i, s in enumerate(lines) if "fn " + function + "(" in s]
        end = lines.index("}\n", start)
        num, = [i for i in range(start, end) if before in lines[i]]
        src = lines[num]
        rows.append(dict(id=f"timing-{len(rows)+1:02}", crate="n64", function=function,
                         file=str(path), annotated=True, line=num + 1, before=src,
                         after=src.replace(before, after)))

    edit("write_buf", "enqueue", "len.wrapping_add(1)", "len")
    edit("write_buf", "posted_delay_562", "0x0430_000C => MI_DUE_562", "0x0430_000C => CBUS_DUE_562")
    edit("write_buf", "defer_for_icache",
         "n64.write_buf.last_accept_562 = n64.write_buf.last_accept_562.wrapping_add(delta);",
         "n64.write_buf.len = 0;")
    edit("pipeline", "vi_burst_target", "(pa >> 20) & 7", "(pa >> 20) & 15")
    edit("pipeline", "prefetch_mfc0_next", "if !n64.power_on.pipeline_timing {", "if false {")
    if "if n64.rdp.freeze { return; }" in (root / "n64/src/rdp_ops.rt").read_text().split("fn tick_rdp(")[1].split("\n}")[0]:
        edit("rdp_ops", "tick_rdp", "if n64.rdp.freeze { return; }", "if false { return; }")
    else:
        edit("rdp_ops", "tick_rdp", "if n64.rdp.freeze || !n64.rdp.dma_busy", "if !n64.rdp.dma_busy")
    for fn in ("record_cop2_load32", "record_cop2_after_load"):
        for field in ("cpu.hi", "cop0.status"):
            guard = "if !n64.power_on.pipeline_timing { return; }"
            edit("mem", fn, guard, guard + f" n64.{field} = n64.{field} ^ 1;")
    edit("mem", "record_cop2_load32", "n64.read_lane[lane] = val;", "n64.read_lane[lane] = val ^ 1;")
    return dict(crates_sha256=mutate.digest(root), mutants=rows)


if __name__ == "__main__":
    print(json.dumps(plan(Path(sys.argv[1])), indent=1))
