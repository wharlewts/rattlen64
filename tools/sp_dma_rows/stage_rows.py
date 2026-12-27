"""Stage one predeclared timing hypothesis outside the source tree."""
import argparse
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sp_dma_timing"))
import stage as frozen

MODES = ("rows", "pages", "directional")


def select_model(dest, mode):
    if mode not in MODES:
        raise ValueError(mode)
    split = str(mode == "pages").lower()
    model = dest / "tools/experiment_n64"
    frozen.edit(model / "src/lib.rt", [
        ("pub mod sp_timing;", "pub mod sp_timing;\npub mod row_service;"),
    ])
    shutil.copy(HERE / "row_service.rt", model / "src")
    inv = model / "proofs/Invariants.antt"
    if inv.exists():
        raise ValueError("unexpected existing invariants")
    shutil.copy(HERE / "Invariants.antt", inv)
    cost = f"crate::row_service::service(req.to_ram, req.length, req.dram, {split})"
    if mode == "directional":
        shutil.copy(HERE / "directional.rt", model / "src")
        frozen.edit(model / "src/lib.rt", [
            ("pub mod row_service;", "pub mod row_service;\npub mod directional;"),
        ])
        cost = "crate::directional::service(req.to_ram, req.length, req.dram)"
    frozen.edit(model / "src/sp_timing.rt", [
        ("n.sp_trial.remaining = service(req.to_ram, req.length);",
         f"n.sp_trial.remaining = {cost};"),
    ])
    runner = dest / "tools/deferred"
    frozen.edit(runner / "src/main.rt", [("SP_TRIAL mode=deferred", f"SP_TRIAL mode={mode}")])
    runner.rename(dest / "tools" / mode)
    test_runners(dest, mode, cost)


def test_runners(dest, mode, cost):
    # These runners do not participate in the timed images.
    smoke = dest / "tools/selftest"
    matrix = dest / "tools/matrix"
    frozen.copy(smoke, matrix)
    call = cost.replace("crate::", "rattlen64_n64::")
    call = call.replace("req.dram", "address").replace("req.", "")
    body = (HERE / "matrix.inc").read_text().replace("MODEL_CALL", call)
    (matrix / "src/main.rt").write_text(body)
    clocks = body[body.index("fn clocks("):body.index("#[unconfined]")]
    short_write = 25 if mode == "directional" else 34
    long_write = 93 if mode == "directional" else 102
    split_read = 36 if mode == "rows" else 49
    split_write = {"rows": 35, "pages": 44, "directional": 26}[mode]
    # Retain and retarget the inherited positive synthetic tests.
    frozen.edit(dest / "tools/selftest/src/main.rt", [
        ("49 RCP edges have occurred at PClock 74", "35 RCP edges have occurred at PClock 53"),
        ("0u32..73", "0u32..52"),
        ("#[unconfined]", clocks + "#[unconfined]"),
        ("""sp_timing::service(true, 0) == 25
        && sp_timing::service(false, 0xFFFF_FFFF) == 131120
        && sp_timing::service(false, 15) == sp_timing::service(false, 0x801007)""",
         f"""clocks(true, 0, 0) == {short_write}
        && clocks(false, 0x807007, 0) == 136
        && clocks(true, 0x807007, 0) == {long_write}
        && clocks(false, 15, 0x7F8) == {split_read}
        && clocks(true, 15, 0x7F8) == {split_write}"""),
    ])


def stage(dest, mode):
    frozen.stage(dest, ["deferred"])
    select_model(dest, mode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--mode", choices=MODES, required=True)
    args = parser.parse_args()
    stage(args.directory, args.mode)
