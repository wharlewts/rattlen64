"""Predict active and blanked guest signatures without modifying the classifier."""
import json
from pathlib import Path

from sp_reference import selected,REPORT,RESULT,digest,old,ref
from sp_reference_check import replay
from sp_polarity_plan import study

PLAN = REPORT.with_name("sp-blank-plan.json")
OBSERVATIONS = PLAN.with_name("sp-blank-results.json")
PATCH = PLAN.parent.parent.parent/"tools/timing_candidate/sp-blank.patch"


def signature(raw):
    return [list(ref.deltas(raw[::2],32)),list(ref.deltas(raw[1::2],24))]


def bounds():
    signatures = study.maps(study.STAGES)[1]
    return [max(s[i][0] for s in signatures) for i in range(2)]


def forecast():
    panel = old.read(RESULT)
    traces = old.read(REPORT)
    predictions = []
    for (name,label,index),entry in zip(selected(panel),traces["rows"],strict=True):
        if name=="silent":
            continue
        source = panel["results"][label][index]
        costs,slots,_,new = replay(entry["seed"],False)
        predictions.append(dict(name=name,label=label,index=index,blank=[list(row) for row in new],
                                durations=costs,slots=slots,issue=source["issue"],bits=source["bits"]))
    return dict(observer=digest(PATCH.read_bytes().replace(b"\n\n", b"\n \n")),source=digest(RESULT.read_bytes()),
                prior=digest(REPORT.read_bytes()),targets=predictions,bounds=bounds(),
                confirmation=23,transfer=24)


if __name__=="__main__":
    print(json.dumps(forecast(),separators=(",",":")))
