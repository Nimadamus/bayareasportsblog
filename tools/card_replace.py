#!/usr/bin/env python3
"""card_replace.py - give an article a NEW unique, freely licensed card photo.

Input tools/card_queries.json {slug: ["commons search~token", ...]} in order of
preference (featured player first, then the team or venue). A candidate is taken only if:
  * its license is CC BY / CC BY-SA / CC0 / public domain (commons_fetch.search),
  * the token appears in the Commons file title (keeps the photo on topic),
  * the file was never credited to another card (CREDITS.txt),
  * the rendered card passes the universal image gate (no baked text, face centred
    and uncut at every listing crop), and
  * its perceptual hash is at least PHASH_MIN away from EVERY other card on the site.
If no candidate passes, the old card is left untouched and the slug is reported as an
EXCEPTION: a failing or duplicate card is never written.

On success: source saved under assets/img/players/, card + derivatives rebuilt,
photo_pick.json and CREDITS.txt updated, and the alt text of that card (every <img>
that shows it, plus og:image:alt / twitter:image:alt) changed to describe the new photo.

  python tools/card_replace.py <slug> ...     # these slugs
  python tools/card_replace.py --all          # every slug in card_queries.json
Progress is written to tools/.card_replace_log.json so a rerun skips finished slugs.
"""
import os, re, sys, json, glob, time, shutil, subprocess, tempfile, html as H
import urllib.request, urllib.error
from PIL import Image
import imagehash

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import commons_fetch as CF
import photo_cards as PC
GATE = PC.GATE
PHASH_MIN = 6
# never a card: costumes, cars, TV sets, opponent pre game portraits, old newsprint
EXCLUDE = re.compile(r'cosplay|comic con|prius|toyota|sidewalks entertainment|pre game 20|cinematograph|'
                     r'newspaper|pre.?game|redskins 2019|bruce bochy texas|sutter.s fort|sutter county|hinshaw|angel pagan|taylor pepper|'
                     r'oracle park 1 2021.07|oracle park 2 2021.07|oracle park 1 2023.11|stierch - 03|stierch - 20|chicago bears|charlotte 49ers|emu eagles|peanuts|seattle mariners september 30 2010|'
                     r'55685551797|hak.ju lee|jae.gyun hwang|55686660123|\b19[0-5]\d\b', re.I)
LOG = 'tools/.card_replace_log.json'
CARDS = 'assets/img/cards'
TMP = tempfile.mkdtemp(prefix='card_replace_')


def get(url):
    req = urllib.request.Request(url, headers=CF.UA)
    for i in range(6):
        try:
            return urllib.request.urlopen(req, timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or i == 5: raise
            if e.code == 429 and int(e.headers.get('Retry-After') or 0) > 60: raise   # long block: skip this file
            time.sleep(15 * (i + 1))
        except Exception:
            if i == 5: raise
            time.sleep(5 * (i + 1))
CF.get = get   # commons_fetch.search uses the same back off


def base_cards():
    for f in os.listdir(CARDS):
        if f.endswith('.jpg') and not re.search(r'-[468]00w\.jpg$', f):
            yield f[:-4]


def hashes():
    out = {}
    for c in base_cards():
        try:
            with Image.open('%s/%s.jpg' % (CARDS, c)) as im: out[c] = imagehash.phash(im)
        except Exception:
            pass
    return out


def used_titles():
    # last credit line per slug wins (a redo supersedes the old photo); slugs with no article are stale
    last = {}
    for ln in open('assets/img/players/CREDITS.txt', encoding='utf-8', errors='replace'):
        m = re.match(r'^([^:]+):\s*(.+?), photo by', ln)
        if not m: continue
        key = m.group(1).strip(); base = key.split(' (')[0]
        if '/' not in base and ' ' not in base and not os.path.exists('articles/%s.html' % base): continue
        last[key] = m.group(2).strip().lower()
    return set(last.values())


def clean_alt(title):
    t = re.sub(r'\.(jpe?g|png)$', '', title[5:], flags=re.I)
    t = re.sub(r'\((cropped|crop|edited|cropped \d+)\)', '', t, flags=re.I)
    t = re.sub(r'\b(DSC|IMG|DSCN|P\d{3,}|_MG)[ _]?\d+\b', '', t, flags=re.I)
    t = re.sub(r'[_\-–—|]+', ' ', t)
    t = re.sub(r'\s*\(\s*\)', '', t)
    t = re.sub(r'\s+\d{1,3}$', '', t.strip())        # trailing gallery index
    t = re.sub(r'\s{2,}', ' ', t).strip(' ,.')
    return t or 'Game photo'


def set_alt(card, alt):
    """Point every alt that belongs to this card at the new description."""
    pat = re.compile(r'<img\b[^>]*cards/%s(?:-\d+w)?\.(?:jpg|webp)[^>]*>' % re.escape(card))
    meta = re.compile(r'(<meta[^>]*(?:og|twitter):image:alt"\s+content=")[^"]*(")')
    a = H.escape(alt, quote=True)
    n = 0
    for f in glob.glob('*.html') + glob.glob('*/*.html') + glob.glob('*/*/*.html'):
        if f.startswith(('node_modules', '.git')): continue
        b = open(f, 'rb').read()
        if ('cards/' + card).encode() not in b: continue
        t = b.decode('utf-8')
        t2 = pat.sub(lambda m: re.sub(r'alt="[^"]*"', 'alt="%s"' % a, m.group(0)) if 'alt="' in m.group(0)
                     else m.group(0).replace('<img', '<img alt="%s"' % a, 1), t)
        if re.search(r'og:image" content="[^"]*cards/%s\.jpg"' % re.escape(card), t2):
            t2 = meta.sub(lambda m: m.group(1) + a + m.group(2), t2)
        if t2 != t:
            open(f, 'wb').write(t2.encode('utf-8')); n += 1
    return n


def try_candidate(r, card, hs):
    src = os.path.join(TMP, 'src.jpg'); out = os.path.join(TMP, 'card.jpg')
    open(src, 'wb').write(get(r['url']))
    with Image.open(src) as im:
        if min(im.size) < 600: return None, 'small'
    why = 'gate'
    for mult in (3.2, 4.2, 5.5, 8.0, 14.0):
        PC.render(src, out, mult)
        g = GATE.check(out, 'card')
        if not g['ok']:
            why = 'gate: ' + '; '.join(g['why'])[:80]; continue
        with Image.open(out) as im: h = imagehash.phash(im)
        near = [c for c, x in hs.items() if c != card and h - x < PHASH_MIN]
        if near:
            return None, 'dup of ' + near[0]
        return (src, out, h), 'ok'
    return None, why


TEAM = [  # last resort per team: still a real, relevant, unique photo of that club or its park
    (('49ers', 'kyle-shanahan', 'brock-purdy', 'jerry-rice', 'jed-york', 'york-family', 'brandon-aiyuk', 'mykel'),
     ['49ers game~49ers', 'Levi\'s Stadium~levi', '49ers football~49ers', 'Candlestick Park 49ers~49ers']),
    (('athletics',), ['Oakland Athletics game~athletics', 'Sutter Health Park~sutter health park', 'Oakland Coliseum~coliseum',
                      'Athletics baseball~athletics']),
    (('giants', 'bryce-eldridge', 'tony-vitello', 'devers', 'barry-bonds', 'jeff-kent', 'bruce-bochy', 'josuar',
      'oracle-park'), ['San Francisco Giants game~giants', 'Oracle Park~oracle', 'AT&T Park~at&t park',
                       'Giants baseball~giants']),
    (('warriors', 'stephen-curry', 'don-nelson', 'oracle-arena'), ['Golden State Warriors game~warriors',
                                                                     'Chase Center~chase center']),
    (('raiders',), ['Raiders game~raiders', 'Allegiant Stadium~allegiant', 'Oakland Raiders~raiders']),
    (('sharks', 'macklin'), ['San Jose Sharks game~sharks', 'SAP Center~sap center']),
    (('cal-', 'big-game'), ['California Golden Bears~golden bears', 'California Memorial Stadium~memorial stadium']),
    (('bay-area', 'welcome', 'devers'), ['San Francisco Bay~bay', 'Golden Gate Bridge~golden gate']),
]


def replace(slug, alts, hs, used, pick, log):
    card = PC.card_name('articles/%s.html' % slug)
    tried = []
    alts = list(alts)
    for keys, extra in TEAM:
        if slug.startswith(keys) or any(k in slug for k in keys):
            alts += [e for e in extra if e not in alts]
    for alt in alts:
        q, tok = (alt.split('~') + [''])[:2]
        time.sleep(3)
        try:
            res = CF.search(q, 50)
        except Exception as e:
            tried.append('%s: search error %s' % (q, e)); continue
        res = [r for r in res if r['title'][5:].strip().lower() not in used
               and tok.lower() in r['title'].lower() and not EXCLUDE.search(r['title'])]
        for r in res[:10]:
            time.sleep(1.5)
            try:
                ok, why = try_candidate(r, card, hs)
            except Exception as e:
                ok, why = None, 'error %s' % e
            if not ok:
                tried.append('%s -> %s' % (r['title'][5:60], why)); print('   x', tried[-1][:150], flush=True); continue
            src, out, h = ok
            prev = log.get(slug, {})
            if prev.get('status') == 'OK':   # redo: drop the rejected photo and its credit
                old = pick.get(slug)
                if old and os.path.exists(old) and 'commons-%s' % slug in old: os.remove(old)
                cr = 'assets/img/players/CREDITS.txt'
                lines = open(cr, encoding='utf-8').read().split('\n')
                lines = [l for l in lines if not l.startswith('%s: %s, photo by' % (slug, prev['title']))]
                open(cr, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
            dst_src = 'assets/img/players/commons-%s.jpg' % slug
            others = [s for s, p in pick.items() if p == dst_src and s != slug]
            if others or os.path.exists(dst_src):
                k = 2
                while os.path.exists('assets/img/players/commons-%s-%d.jpg' % (slug, k)): k += 1
                dst_src = 'assets/img/players/commons-%s-%d.jpg' % (slug, k)
            shutil.copyfile(src, dst_src)
            shutil.copyfile(out, '%s/%s.jpg' % (CARDS, card))
            for d in glob.glob('%s/%s-[468]00w.*' % (CARDS, card)) + ['%s/%s.webp' % (CARDS, card)]:
                if os.path.exists(d): os.remove(d)
            subprocess.check_call([sys.executable, 'tools/card_derivatives.py', card], stdout=subprocess.DEVNULL)
            pick[slug] = dst_src
            json.dump(pick, open('tools/photo_pick.json', 'w'), indent=1)
            title = r['title'][5:].strip()
            used.add(title.lower())
            with open('assets/img/players/CREDITS.txt', 'a', encoding='utf-8') as f:
                f.write('%s: %s, photo by %s, %s, %s\n' % (slug, title, r['artist'][:80], r['lic'], r['page']))
            alt_text = clean_alt(r['title'])
            n = set_alt(card, alt_text)
            hs[card] = h
            log[slug] = dict(status='OK', card=card, title=title, alt=alt_text, pages=n, query=q)
            return
    log[slug] = dict(status='EXCEPTION', card=card, tried=tried[-12:])


def main():
    qs = json.load(open('tools/card_queries.json', encoding='utf-8')); qs.pop('_doc', None)
    only = [a for a in sys.argv[1:] if not a.startswith('--')]
    slugs = list(qs) if '--all' in sys.argv else only
    log = json.load(open(LOG)) if os.path.exists(LOG) else {}
    pick = json.load(open('tools/photo_pick.json'))
    used = used_titles()
    hs = hashes()
    for i, slug in enumerate(slugs):
        if log.get(slug, {}).get('status') == 'OK' and '--redo' not in sys.argv: continue
        if not os.path.exists('articles/%s.html' % slug):
            log[slug] = dict(status='EXCEPTION', tried=['no article']); continue
        replace(slug, qs[slug], hs, used, pick, log)
        json.dump(log, open(LOG, 'w'), indent=1)
        e = log[slug]
        print('%3d %-9s %s  %s' % (i + 1, e['status'], slug[:60], e.get('title', '')), flush=True)
    bad = [s for s in slugs if log.get(s, {}).get('status') != 'OK']
    print('CARD REPLACE ok=%d exceptions=%d' % (len(slugs) - len(bad), len(bad)))
    raise SystemExit(2 if bad else 0)


if __name__ == '__main__':
    main()
