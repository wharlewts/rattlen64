"""Render every held conflict error from the frozen bank-only transfer."""
import math
from pathlib import Path

from critical_page_score import VISITS, locked_report, plan

ROOT = Path(__file__).resolve().parents[2]


def chart():
    with (ROOT/'docs/validation/critical-page-observations.csv').open() as stream:
        visits = locked_report(stream)['visits']
    band = plan()['tolerance']
    scores = [visits[k]['scores']['bank'] for k in VISITS]
    extent = max(1536, math.ceil((max(s['maximum'] for s in scores) + 60) / 512)*512)
    scale = 184 / extent
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 552" role="img">',
           '<title>Held clean LW errors by prime address bit and Count visit</title>',
           '<rect width="980" height="552" rx="14" fill="#101d30"/>',
           '<g font-family="system-ui,sans-serif" fill="#f1f5fa">']

    def label(x, y, s, size=15, anchor='start', fill='#e2eaf3', weight=400):
        out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{fill}" '
                   f'font-size="{size}" font-weight="{weight}">{s}</text>')

    label(30, 40, 'Clean LW  /  Bank-only prediction errors', 26, weight=650)
    label(30, 70, 'Observed minus predicted sum over 2,048 loads. Shading marks the ±1,024 band.', 17)
    label(30, 115, 'XOR bit', 15, weight=600)
    bits = [*range(13, 21), 22]
    for i, bit in enumerate(bits):
        label(56, 155+36*i, bit, 17, 'middle', weight=600)
    colors = ['#4de0ca', '#f8bb65']
    for j, score in enumerate(scores):
        mid = 312 + j*440
        label(mid, 115, f"Visit {VISITS[j]}    ·    {score['misses']} of 54 outside", 18, 'middle', weight=600)
        out.append(f'<rect x="{mid-scale*band}" y="131" width="{2*scale*band}" height="324" fill="#234357"/>')
        for tick in (-band, 0, band):
            x = mid + tick*scale
            out.append(f'<path d="M{x} 131v324" stroke="#98aec2" stroke-dasharray="4 4"/>')
            label(x, 477, f'{tick:+,}' if tick else '0', 14, 'middle')
        for i, bit in enumerate(bits):
            y = 149+36*i
            for off, color in zip((0, 8), colors):
                key = f'cg-b{off}-x{bit}'
                for n, err in enumerate(score['residuals'][key]):
                    cy = y + (-7 if off == 0 else 7) + (n-1)*4
                    out.append(f'<circle cx="{mid+err*scale:.2f}" cy="{cy}" r="3.2" fill="{color}">'
                               f'<title>Bit {bit}, offset {off}, repeat {n+1}, error {err:+,}</title></circle>')
    out.append('<path d="M30 383h920" stroke="#57738a"/>')
    label(30, 523, 'Offset 0', 16, fill=colors[0], weight=600)
    label(124, 523, 'Offset 8', 16, fill=colors[1], weight=600)
    label(246, 523, 'Bits 20 and 22 split banks. Failed padding controls leave timing unresolved.', 16)
    return '\n'.join([*out, '</g>', '</svg>', ''])


if __name__ == '__main__':
    print(chart(), end='')
