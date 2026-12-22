"""Place the Trust My Record simulator promotion in every article, once.

Runs after the page generators (both refresh workflows and the publish workflow),
the same way tools/adsense.py does. New articles need nothing in their HTML.
Change the wording, a link or a rule here, run it, and every article follows.

    python tools/tmr_promo.py            add or refresh the promotion everywhere
    python tools/tmr_promo.py --check    write nothing, fail if a page is out of date
    python tools/tmr_promo.py --remove   take it off every article (rollback)
    python tools/tmr_promo.py --list     print article, sport, matchup and link

The look lives in assets/style.css (search "tmrp") and assets/tmr/*.svg.
"""
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
ARTICLES = ROOT / 'articles'
START, END = '<!-- tmr-promo -->', '<!-- /tmr-promo -->'
BLOCK = re.compile(re.escape(START) + r'.*?' + re.escape(END) + r'\r?\n?', re.S)

# Articles that never carry it: the site's welcome note, a death and an arrest.
SKIP = {
    'welcome-to-bay-area-sports-blog',
    'don-nelson-dies-86-warriors-nellie-ball-run-tmc-curry',
    '49ers-jed-york-arrested-ohio-no-contest-august-2026',
}

TMR = 'https://trustmyrecord.com'
SPORTS = {
    'nfl': ('NFL', '/nfl-simulator/'),
    'nba': ('NBA', '/nba-simulator/'),
    'mlb': ('MLB', '/mlb-simulator/'),
    'nhl': ('NHL', '/nhl-simulator/'),
    'general': ('', '/sports-simulators/'),
}

# First match wins, so these are ordered. Checked against the file name.
SPORT_BY_SLUG = [
    ('general', r'^bay-area-(?!injury)|^bay-area-injury|coliseum-history|candlestick|^(cal|stanford)-|^big-game-|stanford'),
    ('nfl', r'49ers|raiders|purdy|bosa|kaepernick|shanahan|\bnfl\b|levis-stadium|john-lynch|jerry-rice|aiyuk|mac-jones|mykel-williams|jed-york|york-family|flashback-the-catch'),
    ('nba', r'warriors|curry|klay|chase-center|oracle-arena|\bnba\b'),
    ('nhl', r'sharks|celebrini|sap-center|\bnhl\b'),
    ('mlb', r'giants|athletics|\bmlb\b|bonds|bochy|bumgarner|oracle-park|sutter-health|vitello|krukow|eldridge|devers'),
]
# Used only when the file name says nothing.
SPORT_BY_SECTION = {'49ers': 'nfl', 'raiders': 'nfl', 'nfl': 'nfl', 'warriors': 'nba', 'nba': 'nba',
                    'giants': 'mlb', 'athletics': 'mlb', 'mlb': 'mlb', 'sharks': 'nhl', 'nhl': 'nhl'}

# File name word -> the team slug Trust My Record accepts in ?away= and ?home=.
NFL = {n: c + '-' + n for c, ns in {
    'arizona': 'cardinals', 'atlanta': 'falcons', 'baltimore': 'ravens', 'buffalo': 'bills',
    'carolina': 'panthers', 'chicago': 'bears', 'cincinnati': 'bengals', 'cleveland': 'browns',
    'dallas': 'cowboys', 'denver': 'broncos', 'detroit': 'lions', 'green-bay': 'packers',
    'houston': 'texans', 'indianapolis': 'colts', 'jacksonville': 'jaguars', 'kansas-city': 'chiefs',
    'las-vegas': 'raiders', 'los-angeles': 'chargers rams', 'miami': 'dolphins', 'minnesota': 'vikings',
    'new-england': 'patriots', 'new-orleans': 'saints', 'new-york': 'giants jets',
    'philadelphia': 'eagles', 'pittsburgh': 'steelers', 'san-francisco': '49ers', 'seattle': 'seahawks',
    'tampa-bay': 'buccaneers', 'tennessee': 'titans', 'washington': 'commanders'}.items() for n in ns.split()}
NBA = {n: c + '-' + n for c, ns in {
    'atlanta': 'hawks', 'boston': 'celtics', 'brooklyn': 'nets', 'charlotte': 'hornets',
    'chicago': 'bulls', 'cleveland': 'cavaliers', 'dallas': 'mavericks', 'denver': 'nuggets',
    'detroit': 'pistons', 'golden-state': 'warriors', 'houston': 'rockets', 'indiana': 'pacers',
    'la': 'clippers', 'los-angeles': 'lakers', 'memphis': 'grizzlies', 'miami': 'heat', 'milwaukee': 'bucks',
    'minnesota': 'timberwolves', 'new-orleans': 'pelicans', 'new-york': 'knicks',
    'oklahoma-city': 'thunder', 'orlando': 'magic', 'philadelphia': '76ers', 'phoenix': 'suns', 'portland-trail': 'blazers',
    'sacramento': 'kings', 'san-antonio': 'spurs', 'toronto': 'raptors', 'utah': 'jazz',
    'washington': 'wizards'}.items() for n in ns.split()}
NHL = {n: c + '-' + n for c, ns in {
    'anaheim': 'ducks', 'boston': 'bruins', 'buffalo': 'sabres', 'calgary': 'flames',
    'carolina': 'hurricanes', 'chicago': 'blackhawks', 'colorado': 'avalanche', 'dallas': 'stars',
    'edmonton': 'oilers', 'florida': 'panthers', 'los-angeles': 'kings', 'minnesota': 'wild',
    'montreal': 'canadiens', 'nashville': 'predators', 'new-jersey': 'devils',
    'new-york': 'islanders rangers', 'ottawa': 'senators', 'philadelphia': 'flyers',
    'pittsburgh': 'penguins', 'san-jose': 'sharks', 'seattle': 'kraken', 'tampa-bay': 'lightning',
    'vancouver': 'canucks', 'washington': 'capitals', 'winnipeg': 'jets'}.items() for n in ns.split()}
LEAGUES = {'nfl': (NFL, ('49ers', 'raiders')), 'nba': (NBA, ('warriors',)), 'nhl': (NHL, ('sharks',))}
# A rival named in one of these is a player's destination, not an opponent.
NOT_A_GAME = re.compile(r'trade|rumor|next-team|sign|contract|claim|waive|rejects|history')


def sport_for(slug, page):
    for sport, pattern in SPORT_BY_SLUG:
        if re.search(pattern, slug):
            return sport
    section = re.search(r'"articleSection"\s*:\s*"([^"]+)"', page)
    return SPORT_BY_SECTION.get(section[1].lower(), 'general') if section else 'general'


def matchup_for(sport, slug):
    """(our team, opponent) when the file name names exactly one opponent, else None."""
    if sport not in LEAGUES or NOT_A_GAME.search(slug):
        return None
    teams, ours = LEAGUES[sport]
    named = [w for w in dict.fromkeys(slug.split('-')) if w in teams]
    home = next((w for w in named if w in ours), None)
    rivals = [w for w in named if w != home]
    return (home, rivals[0]) if home and len(rivals) == 1 else None


def link_for(sport, slug):
    query = []
    match = matchup_for(sport, slug)
    if match:
        teams = LEAGUES[sport][0]
        query = [('away', teams[match[1]]), ('home', teams[match[0]])]
    query += [('utm_source', 'bayareasportsblog'), ('utm_medium', 'referral'),
              ('utm_campaign', 'simulator_promotion'), ('utm_content', f'{sport}-{slug}')]
    return TMR + SPORTS[sport][1] + '?' + urlencode(query)


def render(sport, slug):
    league = SPORTS[sport][0]
    match = matchup_for(sport, slug)
    kicker = f'{league} Simulator' if league else 'Sports Simulators'
    if match:
        name = lambda w: w if w[0].isdigit() else w.capitalize()
        kicker += f' <i>{name(match[0])} vs. {name(match[1])}</i>'
    run = f'Run a Free {league} Simulation' if league else 'Run a Free Simulation'
    return (
        f'{START}<div class="tmrp tmrp-{sport}" role="complementary" aria-label="Promotion: Trust My Record simulators" data-nosnippet>'
        f'<div class="tmrp-in"><div class="tmrp-top"><span class="tmrp-k">{kicker}</span><span class="tmrp-ad">Promotion</span></div>'
        f'<div class="tmrp-h">Don\'t Just Predict It. <em>Simulate It.</em></div>'
        f'<div class="tmrp-d">Explore projected scores and matchup probabilities with Trust My Record\'s sports simulators.</div>'
        f'<div class="tmrp-go"><a class="tmrp-b" href="{escape(link_for(sport, slug))}" target="_blank" rel="sponsored noopener">'
        f'{run} <span aria-hidden="true">&rarr;</span></a></div>'
        f'<div class="tmrp-by"><span>First run free, no account needed</span><span>Powered by <b>TrustMyRecord.com</b></span></div></div>'
        f'<div class="tmrp-art" aria-hidden="true"></div></div>{END}')


class Outline(HTMLParser):
    """Top level children of <article>: [tag, class, start, words, text]."""
    VOID = {'img', 'br', 'hr', 'source', 'input', 'meta', 'link', 'wbr', 'area', 'col', 'embed', 'track'}

    def __init__(self, page):
        super().__init__(convert_charrefs=True)
        self.lines = [0]
        for m in re.finditer('\n', page):
            self.lines.append(m.end())
        self.kids, self.stack, self.done = [], None, False
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        if self.stack is None:
            if tag == 'article' and not self.done:
                self.stack = []
            return
        if not self.stack:
            line, col = self.getpos()
            self.kids.append([tag, dict(attrs).get('class') or '', self.lines[line - 1] + col, 0, ''])
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack and tag not in self.VOID:
            self.stack.pop()

    def handle_endtag(self, tag):
        if self.stack is None:
            return
        if tag == 'article' and tag not in self.stack:
            self.stack, self.done = None, True
        elif tag in self.stack:
            while self.stack.pop() != tag:
                pass

    def handle_data(self, data):
        if self.stack:
            self.kids[-1][3] += len(data.split())
            self.kids[-1][4] += data


def spot_for(page):
    """Offset of the best paragraph break: past the opening, inside the first third."""
    kids = Outline(page).kids
    first = next((i for i, k in enumerate(kids) if 'byline' in k[1]), -1) + 1
    prose = lambda k: k[0] == 'p' and not k[1]
    total = sum(k[3] for k in kids[first:])
    read = paragraphs = 0
    breaks = []
    for before, after in zip(kids[first:], kids[first + 1:]):
        read += before[3]
        paragraphs += prose(before)
        # Between running text whenever possible, and never after a line that introduces
        # the next one.
        if prose(before) and not before[4].rstrip().endswith(':'):
            # A short line is usually a setup or a punch line, so leave its neighbors alone.
            calm = before[3] >= 22 and (after[0] == 'h2' or after[3] >= 18)
            text = prose(after) or after[0] == 'h2'
            breaks.append((after[2], paragraphs, read, 2 if text and calm else 1 if text else 0))
    # The 0 row is for guides and record lists: a short intro, then one long block.
    for least_p, least_w, share, calm in ((2, 90, .34, 2), (1, 40, .34, 2), (2, 90, .34, 1),
                                          (1, 40, .34, 1), (1, 25, .34, 0), (2, 40, .5, 1), (1, 1, 1, 0)):
        for at, p, words, whole in breaks:
            if p >= least_p and least_w <= words <= total * share and whole >= calm:
                line = page.rfind('\n', 0, at) + 1
                return line if not page[line:at].strip() else at   # keep the indent whole
    return None


def build(slug, page, remove=False):
    clean = BLOCK.sub('', page)
    if (remove or slug in SKIP or '<article' not in clean
            or re.search(r'http-equiv=["\']refresh|name=["\']robots["\'][^>]*noindex', clean, re.I)):
        return clean
    at = spot_for(clean)
    if at is None:
        print(f'::warning::no safe spot for the promotion in {slug}')
        return clean
    newline = '\r\n' if '\r\n' in clean else '\n'
    return clean[:at] + render(sport_for(slug, clean), slug) + newline + clean[at:]


def main(args):
    on = changed = 0
    for path in sorted(ARTICLES.glob('*.html')):
        page = path.read_bytes().decode('utf-8')
        new = build(path.stem, page, '--remove' in args)
        on += START in new
        if '--list' in args and START in new:
            sport = sport_for(path.stem, new)
            print(path.stem, sport, matchup_for(sport, path.stem) or '', link_for(sport, path.stem), sep='\t')
        if new != page:
            changed += 1
            if '--check' in args:
                print('out of date:', path.name)
            elif '--list' not in args:
                path.write_bytes(new.encode('utf-8'))
    if '--list' not in args:
        print(f'TMR promotion on {on} articles, {changed} changed')
    return 1 if '--check' in args and changed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
