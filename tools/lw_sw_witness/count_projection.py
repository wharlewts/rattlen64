"""Run hit counter controls without the specialized slot wrappers."""
from hashlib import sha256
from contextlib import redirect_stdout
from io import StringIO
import json
import sys
from unittest.mock import patch

import mask_projection as trial


PLAN = "8c73794d23b76d15accde78bfec15b302f9d2c14277d1d6f605c35e85e36fab3"
CASES = {key:trial.TARGETS[key] for key in ("baseline","counters","prior")}


def install(crates, variant):
    if variant not in CASES:
        raise ValueError(variant)
    with patch.object(trial,"MASKS",[]):
        trial.install(crates,variant)


def main():
    if sha256((trial.HERE/"count_projection_plan.md").read_bytes()).hexdigest()!=PLAN:
        raise ValueError("unexpected plan")
    if {"-h","--help"}.intersection(sys.argv[1:]):
        trial.main()
    output = StringIO()
    with patch.object(trial,"MASKS",[]), patch.object(trial,"TARGETS",CASES), redirect_stdout(output):
        trial.main()
    result = json.loads(output.getvalue())
    result["plan"] = PLAN
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
