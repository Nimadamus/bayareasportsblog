"""Keep internal home links aligned with the canonical URL after static refreshes."""
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
for folder in (root, root / 'articles', root / 'daily'):
    home = rb'(?:\./)?index\.html' if folder == root else rb'\.\./index\.html'
    pattern = re.compile(rb'(<a\b[^>]*?\bhref=["\x27])(?:' + home +
                         rb'|/index\.html|https://bayareasportsblog\.com/index\.html)(?=["\x27#?])', re.I)
    for path in folder.glob('*.html'):
        raw = path.read_bytes()
        fixed = pattern.sub(rb'\g<1>/', raw)
        if raw != fixed:
            path.write_bytes(fixed)
