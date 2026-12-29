"""Validate 336 model reruns, comparing guest observations separately from step counts."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import dp_score as dp
import log_review as log
from log_review import require
from rdp_replay import ARCHIVE


def compare(before, current, version):
    jobs = log.ledger()
    release = json.loads(ARCHIVE.read_bytes())['release']
    pairs = []
    for folder in (before, current):
        hashes = (folder/'hashes').read_bytes()
        counts, tokens = log.inventory(folder, jobs, sha256(hashes).hexdigest())
        runners = [h.split()[0] for h in hashes.decode().splitlines()]
        require(len(runners) == 2 and all(dp.valid_hash(h) for h in runners), "invalid builds")
        pairs.append((tokens, runners, counts))
    require(pairs[0][0] == pairs[1][0], "changed challenge set")
    changes = {}
    for key, job in jobs.items():
        outputs = []
        for i, folder in enumerate((before,current)):
            inputs, runners, counts = pairs[i]
            path, = (folder/'replayed'/key).glob('*.log')
            digest = sha256(path.read_bytes()).hexdigest()
            if not i:
                parent = release[key] if version == 'release' else job[version+'_sha256']
                require(digest == parent, "wrong parent output")
            status = 'pass' if version == 'release' else job[version+'_result']
            record = dict(job, **{version+'_sha256':digest, version+'_result':status})
            outputs.append(log.session(folder, record, version, counts[key], inputs[key], runners=runners))
        prior, result = outputs
        if parent != digest:
            changes[key] = dict(sha256=digest, steps=[result[0]-prior[0],result[1]-prior[1]],
                                changes=sum(r != s for r,s in zip(result[2],prior[2])),
                                rows=[len(prior[2]),len(result[2])], identical_fields=result[3]==prior[3])
    return dict(runners=pairs[1][1], jobs=len(jobs), changes=changes,
                passed=sum(n>0 for n in pairs[1][2].values()))


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('version', choices=('release','framed','drain'))
    cli.add_argument('before', type=Path)
    cli.add_argument('current', type=Path)
    args = cli.parse_args()
    print(json.dumps(compare(args.before,args.current,args.version),indent=2))
