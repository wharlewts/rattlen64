"""Paired command interventions with one identical primer for both arms."""
from pathlib import Path
import json
from sp_polarity_check import verify_plan,FROZEN
from sp_polarity import jobs,digest,ROOT

PLAN = ROOT/"sp-flip-plan.json"
RESULT = ROOT/"sp-flip-results.json"
PATCH = ROOT.parent.parent/"tools/timing_candidate/sp-flip.patch"
KEYS = tuple(k for k in jobs(False) if not k[-1])


def freeze(folder):
    plan = verify_plan()
    binaries = {f"{policy}-{p}":digest((folder/policy/f"sp{p}").read_bytes())
                for policy in ("overlap","wait") for p in (0,3,6)}
    forecasts = []
    for policy,p,pad,gap,action,_,_ in KEYS:
        target = plan["targets"][f"{policy}-{p}"]
        forecasts.append([target["issue"][pad],target["bits"][f"{gap}-{action}"][pad],
                          target["bits"][f"{gap}-{5-action}"][pad]])
    return dict(parent=FROZEN,ordinal=22,runners=binaries,patch=digest(PATCH.read_bytes()),
                equal=["primer","reference","steps","issue","later_bits"],targets=forecasts)


if __name__=="__main__":
    import sys
    print(json.dumps(freeze(Path(sys.argv[1])),separators=(",",":")))
