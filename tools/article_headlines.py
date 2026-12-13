"""Keep the structured headline tied to the visible article, including refreshed reports."""
import html
import json
import re
from pathlib import Path

ld = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)

def align(path):
    src = path.read_bytes().decode('utf8')
    def label(tag):
        match = re.search(fr'<{tag}\b[^>]*>(.*?)</{tag}>', src, re.S)
        return html.unescape(re.sub('<[^>]+>', '', match[1])).strip() if match else ''
    heading, title = label('h1'), label('title')
    if not heading:
        return
    def update(match):
        item = json.loads(match[2])
        if not isinstance(item, dict):
            return match[0]
        if item.get('@type') in ('NewsArticle', 'Article', 'BlogPosting'):
            if item.get('headline') == heading:
                return match[0]
            item['headline'] = heading
        elif item.get('@type') == 'BreadcrumbList' and item.get('itemListElement'):
            last = item['itemListElement'][-1]
            if last.get('name') in (title, heading) or not str(last.get('item','')).endswith('/'+path.name):
                return match[0]
            last['name'] = title or heading
        else:
            return match[0]
        return match[1] + json.dumps(item, ensure_ascii=False, separators=(',', ':')).replace('<',r'\u003c') + match[3]
    new = ld.sub(update, src)
    if new != src:
        path.write_bytes(new.encode('utf8'))

if __name__ == '__main__':
    for path in Path('articles').glob('*.html'):
        align(path)
