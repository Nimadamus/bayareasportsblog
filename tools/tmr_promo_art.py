"""Draw assets/tmr/*.svg, the pictures in the Trust My Record promotion.

Many simulated paths leave one ball and land as a spread of outcomes, over the lines
of that sport's playing surface. Illustration only: no scores and no percentages.
Run by hand only when the artwork changes.
"""
from pathlib import Path
import math

OUT = Path(__file__).resolve().parent.parent / 'assets' / 'tmr'
W, TALL = 260, 360
TEAL, GOLD = '#7fd6c2', '#e9c882'

SURFACE = {
    # yard lines and hash marks
    'nfl': ''.join(f'<path d="M{x} -50V310"/>' for x in range(20, 260, 40))
           + ''.join(f'<path d="M{x} {y}v7"/>' for x in range(28, 260, 8) for y in (92, 161)),
    # the lane, the free throw circle and the three point line
    'nba': '<path d="M260 88h-96v84h96M164 88a42 42 0 0 0 0 84M260 24h-34a118 118 0 0 0 0 212h34"/>'
           '<circle cx="240" cy="130" r="9"/><path d="M252 112v36"/>',
    # the infield and the outfield fence
    'mlb': '<path d="M30 130L122 38L214 130L122 222ZM122 38L230 -70M122 222L230 330M150 -40a200 200 0 0 1 0 340"/>'
           '<circle cx="122" cy="130" r="13"/><path d="M116 32h12v12h-12zM208 124h12v12h-12zM116 216h12v12h-12z"/>',
    # the blue line, two face off circles and the crease
    'nhl': '<path d="M74 -50V310M82 -50V310M232 -50V310M232 108a24 24 0 0 0 0 44"/>'
           '<circle cx="158" cy="62" r="36"/><circle cx="158" cy="198" r="36"/>'
           '<circle cx="158" cy="62" r="3"/><circle cx="158" cy="198" r="3"/>',
    'general': ''.join(f'<path d="M0 {y}H260"/>' for y in range(-26, 310, 26))
               + ''.join(f'<path d="M{x} -50V310"/>' for x in range(26, 260, 26)),
}
BALL = {
    'nfl': '<g transform="rotate(-24 34 130)"><path d="M12 130Q34 108 56 130Q34 152 12 130Z" fill="#ff5233"/>'
           '<path d="M25 130h18M29 126v8M34 126v8M39 126v8" stroke="#07100f" stroke-width="2"/></g>',
    'nba': '<circle cx="34" cy="130" r="18" fill="#ff5233"/><path d="M16 130h36M34 112v36M22 117q9 13 0 26M46 117q-9 13 0 26" stroke="#07100f" stroke-width="1.8" fill="none"/>',
    'mlb': '<circle cx="34" cy="130" r="17" fill="#f2efe6"/><path d="M23 117q9 13 0 26M45 117q-9 13 0 26" stroke="#ff5233" stroke-width="2.2" stroke-dasharray="3 2" fill="none"/>',
    'nhl': '<path d="M14 126v9a20 8 0 0 0 40 0v-9z" fill="#c23a20"/><ellipse cx="34" cy="126" rx="20" ry="8" fill="#ff5233"/>',
    'general': '<circle cx="34" cy="130" r="9" fill="#ff5233"/><circle cx="34" cy="130" r="17" fill="none" stroke="#ff5233" stroke-width="2"/>',
}


def draw(sport, band=False):
    """The tall picture beside the text, or the short band above it on phones."""
    lanes, reach, x0, x1, longest = (9, 26, 190, 194, 112) if band else (15, 100, 168, 172, 66)
    paths, bars = [], []
    for i in range(lanes):
        off = (i - (lanes - 1) / 2) / ((lanes - 1) / 2)        # -1 to 1
        y = 130 + off * reach
        weight = math.exp(-(off - .12) ** 2 / .16)              # an illustrative bell shape
        color = GOLD if off > -.02 else TEAL
        mid = (58 + x0) // 2
        paths.append(f'<path d="M58 130C{mid - 8} 130 {mid + 4} {y:.1f} {x0} {y:.1f}" stroke="{color}" stroke-opacity="{.3 + .6 * weight:.2f}"/>')
        thick = 4.6 if band else 9
        bars.append(f'<rect x="{x1}" y="{y - thick / 2:.1f}" width="{8 + longest * weight:.0f}" height="{thick}" rx="1.5" fill="{color}" fill-opacity="{.45 + .55 * weight:.2f}"/>')
    box = '14 100 302 60' if band else f'0 {-(TALL - W) // 2} {W} {TALL}'
    wide, high = box.split()[2:]
    lines = '' if band else f'<g fill="none" stroke="#f2efe6" stroke-opacity=".13" stroke-width="1.6">{SURFACE[sport]}</g>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" width="{wide}" height="{high}">{lines}'
            f'<g fill="none" stroke-width="1.5">{"".join(paths)}</g>{"".join(bars)}{BALL[sport]}</svg>\n')


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    for sport in SURFACE:
        (OUT / f'{sport}.svg').write_bytes(draw(sport).encode())
        (OUT / f'{sport}-band.svg').write_bytes(draw(sport, band=True).encode())
