"""Render empirical ranges for the two fixed-index clean LW experiments."""
from pathlib import Path
from xml.sax.saxutils import escape

import critical_bank_score as lower
import critical_expansion_score as upper
from critical_phase_score import VISITS

ROOT = Path(__file__).resolve().parents[2]
TABLES = ROOT / 'docs/validation'
HOT = 18432
N = 2048
MODEL = (103652 - HOT) / N


def ranges(name, scorer, states):
    with (TABLES / f'critical-{name}-observations.csv').open(newline='') as f:
        result = scorer.report(f)
    for visit in VISITS:
        row = result['visits'][visit]
        if row['errors'] or not all(g['controls'] for g in row['groups'].values()):
            raise ValueError('failed experimental controls')
        for label, interval in row['sums'].items():
            if label.endswith('-hot') and tuple(interval) != (HOT, HOT):
                raise ValueError('unexpected reference')
    for state, label in states:
        spans = []
        for visit in VISITS:
            bounds = [v for k, v in result['visits'][visit]['sums'].items() if k.endswith('-'+state)]
            spans.append(((min(a for a, _ in bounds) - HOT) / N,
                          (max(b for _, b in bounds) - HOT) / N))
        yield label, spans


def scale(value):
    if not 32 <= value <= 43:
        raise ValueError('observation outside chart scale')
    return 228 + (value - 32) * 49


def chart():
    rows = list(ranges('bank', lower, [('same', 'Same bank'), ('split', 'Bit 20 changed')]))
    rows.extend(ranges('expansion', upper, [('same', 'Same bank'), ('split', 'Bit 20 changed'),
                                            ('remote', 'Bit 22 changed')]))
    ink, dim = '#f2f7ff', '#b9c9df'
    a, b, model = '#59e3c5', '#73adff', '#ffbd72'
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 413" role="img" aria-labelledby="title desc">',
             '<title id="title">Clean LW conflict cost over a hot access</title>',
             '<desc id="desc">Observed ranges by priming bank and visit. The model gives 41.61 clocks for every placement.</desc>',
             '<rect width="800" height="413" rx="14" fill="#101e34"/>',
             '<g font-family="DejaVu Sans, sans-serif">']

    def label(x, y, text, color=ink, size=14, weight=400, anchor='start'):
        parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" '
                     f'text-anchor="{anchor}">{escape(str(text))}</text>')

    label(24, 33, 'Extra clocks per dependent LW', size=21, weight=700)
    label(24, 57, 'Conflict minus hot reference   /   2,048 iterations per visit', dim)
    for x, caption, color in [(450, 'Visit 2011', a), (562, 'Visit 2015', b), (674, 'Model', model)]:
        parts.append(f'<rect x="{x}" y="23" width="12" height="12" rx="3" fill="{color}"/>')
        label(x+18, 34, caption, color)
    for tick in range(32, 44):
        x = scale(tick)
        parts.append(f'<path d="M{x} 96V365" stroke="#334460"/>')
        label(x, 86, tick, dim, 13, anchor='middle')
    label(24, 111, 'LOWER 4 MiB', dim, 12, 700)
    label(24, 231, 'UPPER 4 MiB', dim, 12, 700)
    parts.append(f'<path d="M{scale(MODEL):.2f} 96V365" stroke="{model}" stroke-dasharray="5 4" stroke-width="2"/>')
    for (name, spans), y in zip(rows, [139, 181, 257, 299, 341], strict=True):
        label(24, y+5, name)
        for (lo, hi), center, color in zip(spans, [y-6, y+6], [a, b]):
            parts.append(f'<path d="M{scale(lo):.2f} {center}H{scale(hi):.2f}" stroke="{color}" stroke-width="5"/>')
            for value in (lo, hi):
                parts.append(f'<circle cx="{scale(value):.2f}" cy="{center}" r="3.5" fill="{color}"/>')
    label(24, 392, 'Observed ranges on one warm console. Clock estimates assume consecutive Count reads.', dim, 13)
    return '\n'.join(parts + ['</g>', '</svg>', ''])


if __name__ == '__main__':
    print(chart(), end='')
