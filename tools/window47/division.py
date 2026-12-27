"""Compare signed division payloads and FCSR under warm synthetic initial states."""
import argparse
import csv
from pathlib import Path
import sys

from polling import records, RUNNER

FIXED = "fa7cfec7ad38520db045318b2916f1e8bef875a09ff76615ba35cd5b1fe6ed5e"

IMAGES = {
    'fpdivs': '5d8a4ba4afadcf1df677b1ce877f05ff5d6cb2f880ad066e2dfd7626ec1c2cc1',
    'fpdivd': '862c4a366fb7d194cf8988b3180b63fe00937c5f9b53d0ba10e19b8afb06ad56',
}


def compare(root, modes=('default', 'pipeline', 'new-default', 'new-pipeline', '1', '2', '3')):
    seen = set()
    yield ['image', 'packet'] + [m+'_'+k for m in modes for k in ('hi', 'lo', 'fcsr')]
    for image in IMAGES:
        runs = [records(root, image, m, seen, images=IMAGES, width=3,
                        runner=FIXED if m.startswith('new-') else RUNNER,
                        engine=m.removeprefix('new-')) for m in modes]
        for j in range(0, 108, 3):
            label = runs[0][j]['name'].split('::')[0]
            values = []
            for rows in runs:
                guard, result, csr = rows[j:j+3]
                names = [r['name'] for r in (guard, result, csr)]
                if (names != [label+'::'+k for k in ('completion', 'result', 'fcsr')]
                        or guard['observed'] or csr['detail'] != 0x1000000):
                    raise ValueError(f'invalid packet {image} {label}')
                values.extend(f'{v:08x}' for v in (result['aux'], result['detail'], csr['aux']))
            yield [image, label, *values]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    csv.writer(sys.stdout, lineterminator='\n').writerows(compare(parser.parse_args().root))
