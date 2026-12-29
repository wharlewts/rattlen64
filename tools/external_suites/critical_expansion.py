"""Build and replay the mirrored Expansion Pak address controls."""
from hashlib import sha256
import json

from critical_bank import EXPANSION as LAYOUTS, main, validate
import restore
from restore_replay import pinned


PLAN_SHA = 'd4688fec81684a371337730becb279d47586d2f72b3be1b529816181c8a919fc'


def plan():
    raw = (restore.TABLES/'critical-expansion-plan.json').read_bytes()
    if sha256(raw).hexdigest() != PLAN_SHA:
        raise ValueError('expansion plan changed')
    return json.loads(raw)


def inventory():
    data = pinned(restore.TABLES/'critical-expansion.csv', plan()['inventory_sha256'])
    return validate(data, LAYOUTS)


if __name__ == '__main__':
    main(LAYOUTS, inventory, __doc__)
