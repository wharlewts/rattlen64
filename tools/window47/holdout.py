"""Validate the four unseen warm images against frozen Window 53 binaries."""
import argparse
import csv
from pathlib import Path
import sys

from polling import records, RUNNER

IMAGES = {
    'check0': 'e34aab692586281af5f4ee4385bf5ab41029328ebb640f34d448fbd8ba28f050',
    'check24': '794b677896a385fe8545e0de4c9b1d68b761365e98c523f427ef472b82a14a9f',
    'check48': 'fbe3313fad491d43c290629e3786db531060c82fb9dba10035889b020541de09',
    'check80': 'fc2427a21c046b584c48e60e0b3c38cfd62d949812aebdeb3ab68e5e1e036cb6',
}
RUNNERS = {
    'fifo-off': '41bdc7874146ea0995968deb90e239f4004afd5c1827d58dfd9c4239e2d78abc',
    'fifo-mmio': 'd159a6ecfe7c6228194655ccb7ec43f2cbeee825fb32f296ad7c758c1b130b24',
    'fifo-deferred': '897d294924cbb4c3c5d3b8770825ec101b1a81643a5e8b37925b8e7408d7391a',
}


def summarize(root):
    seen = set()
    modes = ['default', 'pipeline', *RUNNERS, '1', '2', '3']
    output = [['profile', 'id', 'transfer'] +
              [m+'_'+field for m in modes for field in ('polls', 'count')]]
    baseline = None
    for profile in IMAGES:
        runs = [records(root, profile, m, seen, images=IMAGES,
                        runner=RUNNERS.get(m, RUNNER),
                        engine='pipeline' if m in RUNNERS else m) for m in modes]
        if baseline is None:
            baseline = runs[0]
        for j, group in enumerate(zip(*runs, strict=True)):
            ref = baseline[j]
            fields = ['id', 'index', 'name', 'expected', 'observed']
            if j%9 != 2:
                fields += ['aux', 'detail']
            if any(r[k] != ref[k] for r in group for k in fields):
                raise ValueError(f'non-timing mismatch {profile} record {j}')
            if j%9 == 2:
                output.append([profile, ref['id'], ref['name'].split('::')[0]] +
                              [r[k] for r in group for k in ('aux', 'detail')])
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    csv.writer(sys.stdout, lineterminator='\n').writerows(summarize(parser.parse_args().root))
