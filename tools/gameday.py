"""Refresh fan modules after static page generation. Run from the project root."""
from pathlib import Path
from html import escape
from urllib.parse import urlsplit
import re

# Add approved HTTPS destinations by team slug only after updating ownership
# and editorial standards. Sponsor values are (business name, URL) pairs.
affiliates = {}
sponsors = {}
teams = {
    '49ers': ('49ers','49ers.com/tickets/', 'levis-stadium-guide*'),
    'warriors': ('Warriors','nba.com/warriors/tickets','chase-center-guide*'),
    'giants': ('Giants','mlb.com/giants/tickets','oracle-park-mccovey*'),
    'sharks': ('Sharks','nhl.com/sharks/tickets/','sap-center-guide*'),
    'athletics': ('Athletics','mlb.com/athletics/tickets','sutter-health-park-mlb*'),
}
venues = {
    '49ers': "Levi's Stadium parking and transit",
    'warriors': 'Chase Center visitor guide',
    'sharks': 'SAP Center parking and entry guide',
    'giants': 'Oracle Park and McCovey Cove guide',
    'athletics': 'Sutter Health Park guide',
}

def paid(url, label):
    assert urlsplit(url).scheme == 'https' and urlsplit(url).hostname
    return f'<a rel="sponsored nofollow" href="{escape(url)}">{escape(label)}</a>'

def render(path, team=None):
    p = Path(path)
    s = p.read_bytes().decode('utf8')
    prefix = '../' if p.parent.name == 'articles' else ''
    css = f'<link rel="stylesheet" href="{prefix}assets/fans.css">'
    if css not in s:
        s = s.replace('</head>',css+'\n</head>',1)
    body = ''
    if team:
        name, tickets, pattern = teams[team]
        guide, = Path('articles').glob(pattern+'.html')
        body = f'<strong>Going to {"an" if team == "athletics" else "a"} {name} game?</strong><a href="https://www.{tickets}">Official tickets</a>'
        if p != guide:
            body += f'<a href="{prefix}{guide}">{venues[team]}</a>'.replace(chr(92),'/')
        else:
            body += '<a href="bay-area-sports-venues-guide.html">Compare Bay Area stadiums and arenas</a>'
            for schedule in sorted(Path('articles').glob(team+'-*-schedule-season-hub.html')):
                body += f'<a href="{schedule.name}">{name} game schedule</a>'
        if team == 'giants' and not prefix:
            body += '<a href="articles/oracle-park-transit-bart-caltrain-giants.html">Oracle Park by BART or Caltrain</a>'
        if team in affiliates:
            body += '<small>We may earn a commission if you buy through this link.</small>'+paid(affiliates[team],'Compare ticket prices')
        if team in sponsors:
            business,url = sponsors[team]
            body += '<div>Paid sponsor &middot; '+paid(url,business)+'</div>'
    else:
        body = '''<strong>This weekend in Bay Area sports</strong>
Get a heads-up when our free Friday email launches. Expect one game worth watching, one fan argument and one tip for getting to the stadium.'''
    if path == 'index.html':
        body = ('<strong>Plan your game day</strong><nav aria-label="Fan guides">'
                '<a href="articles/bay-area-sports-venues-guide.html">Stadium guides</a>'
                '<a href="articles/oracle-park-transit-bart-caltrain-giants.html#trip-heading">Oracle Park train calculator</a>'
                '<a href="articles/sutter-health-park-mlb-guide-dimensions-capacity.html#park-budget">A’s ticket budget</a>'
                '<a href="articles/sharks-2026-27-roster-depth-chart.html">Sharks ice time</a></nav>'
                '<hr style="border:0;border-top:1px solid #355451;margin:20px 0">' + body)
    if not prefix:
        body += '''<form action="https://formsubmit.co/nj2121@gmail.com" method="post">
<input type="hidden" name="_subject" value="Friday email launch request">
<label for="fan-email">Email</label><input id="fan-email" type="email" autocomplete="email" name="email" required>
<button type="submit">Notify me at launch</button></form>
<small>Request one launch notice for our free Friday email via FormSubmit. <a href="privacy.html">Privacy</a></small>'''
    else:
        body += '<a href="/#fans">Friday email</a>'
    body += f'<a href="{prefix}feed.xml">RSS feed</a><a href="{prefix}contact.html#partner">Sponsor a guide</a>'
    block = '<!-- fans --><aside id="fans" class="bay-fans" aria-label="Fan resources">'+body+'</aside><!-- /fans -->'
    if '<!-- fans -->' in s:
        s = re.sub('<!-- fans -->.*?<!-- /fans -->',lambda _:block,s,flags=re.S)
    elif prefix:
        s = s.replace('</article>',block+'\n</article>',1)
    else:
        pos = list(re.finditer('</section>',s))[1 if path=='index.html' else 0].end()
        s = s[:pos]+'\n'+block+s[pos:]
    assert s.count(block)==1 and css in s,p
    if s != p.read_bytes().decode('utf8'):
        p.write_bytes(s.encode('utf8'))

render('index.html')
render('articles/oracle-park-transit-bart-caltrain-giants.html','giants')
render('articles/bay-area-sports-venues-guide.html')
for slug, (_, _, pattern) in teams.items():
    render(slug+'.html',slug)
    for glob in [pattern,slug+'-*-schedule-season-hub']:
        for page in Path('articles').glob(glob+'.html'):
            render(page,slug)
