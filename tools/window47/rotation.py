"""Reduce all 24 counterbalanced SP DMA images. No captured binaries required for scoring."""
import argparse
import csv
from pathlib import Path
import sys

from holdout import RUNNERS as FROZEN
from polling import records

RUNNERS = {
    **FROZEN,
    "fifo-rows": "7912fb2e2b9102a8ef1a0105a988b514059d107572d77cae1378aed9e7e16d74",
    "fifo-pages": "d968b94d13e7db717b695b381420126142937b3aa1030c0c6f83b956248b344f",
    "fifo-directional": "7e8b2a35b3194db0987902fe820af494cbaa287326f1dd186832f4a746b16b8b",
}

IMAGES = {
    'rowx00': '501fd18485a4d4a4132e46b0c6ffac29520be9fb9afd057919fe3086b34cf67d',
    'rowx01': '787e40e50b05fea4156e1360bfdac46dec7c96b6f4d0470b58ebb3932b1515d0',
    'rowx02': '1033141367439cde8478b7bcf21c4b3fecb31ff48877f012ecf9e8770ff75a24',
    'rowx03': 'd41427f6ad8a77f78ce1125422b4c73b8e97b748eef70fb0099d408433ad3cb0',
    'rowx04': '0445a4b7763969a28eb08eaaf3c5f67f2e539b066021b737637046f4d950f9d6',
    'rowx05': 'f126774f2a0479fe6649c36d64d3a0849b6ea105fb6029c3587a90816eaf5a08',
    'rowx06': '5a13b3d5ec4c4552f68c5b502c4e9126a18cb81a430c71daf10d8ca815c14955',
    'rowx07': 'd163a5520ad2b6ec3539cc89f4f701f6e16d579c40bd66b334a45d6a7d76999b',
    'rowx08': '8386faa00eff332eb5c780d8655c95ffec85cd796ffcc569ad9d68f1782f4870',
    'rowx09': 'c9d6de474e0a1cc2453f1815dd435001fd334dcc8c378bdf605d6cb6d87d5cad',
    'rowx10': 'bdef293946ee686f507c7e57839364058f34cfe93b4803dbe652b0a03a8b1970',
    'rowx11': 'e20b6c2b75136da82683dd89da4a79ca61901bc640c7c7cfb1e3de069adb7138',
    'rows00': '139b1aa35678daffd18d5d2948095d19b58dbd970bf937cb8194cc20693d9e0b',
    'rows01': '90531a54403c4abc9035629fab611526104c4a2192deb36b2a4e6e7478fcb23a',
    'rows02': '7116e7b5f17f35e5dd11e1bd8acaad24dac7e0111a6371ba89fc7df0b81217cd',
    'rows03': 'f67d65516a1aca29c3b4210c2409f5af82bfc562f89c469d5f1fb98d316b4599',
    'rows04': '414f7f3aa0d22038c4fdf1ea9583773cbe882776c091a5db6370a1c7fbc19676',
    'rows05': '99b028ad9d9d875209535c3751f5da7e9187c20cd39737d86ef099b4e5cfc074',
    'rows06': '576534cc75968f617d767583f232bab6d1d03f40d39adfc5e02acc763ed87131',
    'rows07': '195df9f531bfe3377e91273878972402a4982b3c09063b4ac5d14ddcda48d7aa',
    'rows08': 'd0d6e8716eba9dd665a1102cc9f2ae7a8709745387bf20577d34228dd85ed6a9',
    'rows09': '2bea4f281e2c92ffd24aac90b2e2eb3994c8e8fa9da77e8d43ddde3b361ae9f1',
    'rows10': 'fe31d6145a7873e6d6f4a728b231a923133e91859983424d2e47e63447bd92bf',
    'rows11': 'c37ac5f8c63501b2c2499a5504a98c84a4b9881a228a8bf4a144ecd21149b6fe',
}
PACKETS = [f'{op}_{direction}' for direction in ('read', 'write')
           for op in ('contig24', 'three8', 'control', 'one8', 'one16', 'two8')]


def packet(profile, slot):
    return PACKETS[(int(profile[-2:])+slot) % len(PACKETS)]


def reduce_runs(root, modes=(*RUNNERS, '1', '2', '3')):
    seen = set()
    yield ['profile', 'slot', 'transfer'] + [m+'_'+k for m in modes for k in ('polls', 'count')]
    for profile in IMAGES:
        runs = [records(root, profile, m, seen, images=IMAGES,
                        runner=RUNNERS.get(m), engine='pipeline') for m in modes]
        for j, group in enumerate(zip(*runs, strict=True)):
            slot, field = divmod(j, 9)
            label = packet(profile, slot)
            if group[0]['name'].split('::')[0] != label:
                raise ValueError(f'unexpected packet at {profile} slot {slot}')
            fields = ['name', 'expected', 'observed']
            if field != 2:
                fields.extend(['aux', 'detail'])
            if any(row[f] != group[0][f] for row in group for f in fields):
                raise ValueError(f'non-timing mismatch at {profile} record {j}')
            if field == 2:
                yield [profile, slot, label] + [r[k] for r in group for k in ('aux', 'detail')]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    csv.writer(sys.stdout, lineterminator='\n').writerows(reduce_runs(parser.parse_args().root))
