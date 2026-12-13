"""Restore AdSense on public content pages after static generators run."""
from pathlib import Path
import re

skip = {'404', 'contact', 'search', 'privacy', 'editorial-standards',
        'about', 'corrections', 'betting'}
tag = (b'<script async src="https://pagead2.googlesyndication.com/pagead/js/'
       b'adsbygoogle.js?client=ca-pub-3995543166394162" crossorigin="anonymous"></script>')
count = 0
for folder in (Path('.'), Path('articles'), Path('daily')):
    for page in folder.glob('*.html'):
        if page.stem in skip or page.stem.startswith('google'):
            continue
        data = page.read_bytes()
        if re.search(br'http-equiv=["\x27]refresh|name=["\x27]robots["\x27][^>]*noindex', data, re.I):
            continue
        if b'adsbygoogle.js' not in data:
            end = data.lower().index(b'</head>')
            newline = b'\r\n' if b'\r\n' in data else b'\n'
            data = data[:end] + tag + newline + data[end:]
            page.write_bytes(data)
        if data.count(tag) != 1 or data.index(tag) > data.lower().index(b'</head>'):
            raise ValueError(page)
        count += 1
print(f'AdSense installed on {count} pages')
